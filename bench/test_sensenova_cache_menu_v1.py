"""Stable completed-write declarations must never reopen execution."""
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from sensenova_test_plugin_v1 import ROOT, BINARY, load_plugin


class CacheMenuTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='incise-cache-menu-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'changes.md'
        shutil.copyfile(ROOT / 'corpus/documents/changelog.md', self.path)
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',
            standard_tools=['section_edit', 'md_outline'], serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.context = dict(session_id='cache', task_id='task', turn_id='turn', model='sensenova-loop-9b-q8')
        self.env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': ''})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.prompt = f'In {self.path}, Add a sentence to the [1.4.2] release itself -- not to any of its subsections -- saying "This release is a hotfix."'
        self.request = {'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
            for name in ('read_file', 'terminal', 'section_edit', 'md_outline')],
            'messages': [{'role': 'system', 'content': 'Operator'}, {'role': 'user', 'content': self.prompt}],
            'temperature': 1, 'top_p': .95, 'max_tokens': 4096, 'parallel_tool_calls': False}
        self.adapter.pre_llm_call(user_message=self.prompt, **self.context)
        self.state = self.adapter._states[self.adapter._key('cache', 'task')]
        self.assertEqual(self.state.spec.schema['name'], 'section_append_target')

    def narrow(self, request=None):
        result = self.adapter.llm_request(request=copy.deepcopy(request or self.request), **self.context)
        return result['request']

    def test_real_write_retains_exact_schema_and_both_repeat_guards_stay_closed(self):
        before = self.path.read_bytes()
        initial = self.narrow()
        name = self.state.spec.schema['name']
        result = self.adapter.tool_execution(tool_name=name, args={},
            next_call=lambda args: self.adapter.execute(name, args, **self.context), **self.context)
        value = json.loads(result)
        self.assertTrue(value['changed'])
        self.assertTrue(value['verification']['verified'])
        after = self.path.read_bytes()
        self.assertNotEqual(before, after)
        final = self.narrow()
        self.assertEqual(json.dumps(initial['tools']), json.dumps(final['tools']))
        self.assertIn('missing or false', final['messages'][-1]['content'])
        self.assertIn('never repeat', final['messages'][-1]['content'])
        self.assertEqual(self.request['messages'][-1]['content'], self.prompt)
        refused = self.adapter.pre_tool_call(name, args={}, **self.context)
        self.assertIn('already succeeded', refused['message'])
        with patch.object(self.plugin.runner, 'invoke', side_effect=AssertionError('No second CLI call')):
            repeated = json.loads(self.adapter.execute(name, {}, **self.context))
        self.assertIn('already succeeded', repeated['error'])
        self.assertEqual(self.path.read_bytes(), after)

    def test_other_models_readonly_and_nonordinary_compositions_keep_old_closure(self):
        self.narrow()
        for change in ('other-model', 'readonly', 'nonordinary', 'remaining-steps'):
            with self.subTest(change=change):
                self.state.completed = True
                self.state.sense_nova = change != 'other-model'
                self.state.spec.write = change != 'readonly'
                self.state.prepared_reply_only = change != 'remaining-steps'
                request = copy.deepcopy(self.request)
                if change == 'nonordinary':
                    request['tools'] = [tool for tool in request['tools'] if tool['function']['name'] not in ('read_file', 'terminal')]
                final = self.narrow(request)
                self.assertNotIn('section_append_target', [tool['function']['name'] for tool in final['tools']])

    def test_completed_forced_choice_clears_while_foreign_choice_and_controls_survive(self):
        self.narrow()
        self.state.completed = True
        request = copy.deepcopy(self.request)
        request['tool_choice'] = {'type': 'function', 'function': {'name': 'section_append_target'}}
        final = self.narrow(request)
        self.assertEqual(final['tool_choice'], 'auto')
        request['tool_choice']['function']['name'] = 'terminal'
        final = self.narrow(request)
        self.assertEqual(final['tool_choice'], request['tool_choice'])
        for field in ('temperature', 'top_p', 'max_tokens', 'parallel_tool_calls'):
            self.assertEqual(final[field], request[field])


if __name__ == '__main__':
    unittest.main()
