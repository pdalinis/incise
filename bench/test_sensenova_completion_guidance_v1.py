"""Completion framing must retain genuine evidence and unfinished edit capability."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sensenova_test_plugin_v1 import BINARY, load_plugin


class CompletionGuidanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='incise-completion-evidence-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'document.md'
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit', 'frontmatter_edit'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.state = self.plugin.safe_routed.RoutedState('turn', None, sense_nova=True)
        self.state.ordinary_coding = True
        self.adapter._states[('session', 'task')] = self.state
        self.context = dict(session_id='session', task_id='task', turn_id='turn',
                            model='sensenova-loop-9b-q8')
        self.environment = patch.dict(os.environ, {'INCISE_BIN': str(BINARY.resolve())})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def edit(self, name, args):
        return json.loads(self.adapter.tool_execution(
            tool_name=name, args=args, next_call=lambda value: self.plugin._handle_edit(name, value),
            **self.context))

    def test_actual_checkbox_states_and_complete_receipts_are_retained_without_extra_io(self):
        original = '# Work\n\n## Tasks\n\n- [x] finished task\n- [ ] open task\n'
        self.path.write_text(original)
        observed = {}
        calls = []
        invoke = self.plugin.runner.invoke
        def actual(argv):
            calls.append(argv)
            result = invoke(argv)
            if argv[0] in {'lists', 'items', 'check'}:
                observed[argv[0]] = result[1]
            return result
        with patch.object(self.plugin.runner, 'invoke', side_effect=actual):
            result = self.edit('list_edit', {'path': str(self.path), 'action': 'add-item',
                'list': {'heading': 'Tasks'}, 'text': 'new unchecked task'})
        self.assertEqual(self.path.read_text(), original + '- [ ] new unchecked task\n')
        self.assertEqual(result['inspection']['reports'], [observed['lists']])
        self.assertEqual(result['readback']['report'], observed['items'])
        self.assertEqual(result['verification']['report'], observed['check'])
        self.assertEqual([item['checked'] for item in result['readback']['report']['list']['items']],
                         [True, False, False])
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(result['hash'], digest)
        self.assertEqual(result['readback']['hash'], digest)
        self.assertTrue(result['verification']['verified'])
        operations = [call[0] for call in calls]
        self.assertEqual(operations.count('list-add-item'), 1)
        self.assertEqual(operations.count('items'), 1)
        self.assertEqual(operations.count('check'), 1)
        self.assertEqual(list(result)[-1], 'completion_guidance')
        self.assertIn('not checked items', result['completion_guidance'])

    def test_first_key_does_not_close_the_remaining_edit_or_change_request_controls(self):
        self.path.write_text('# Release\n\nKeep the body.\n')
        first = self.edit('frontmatter_edit', {'path': str(self.path), 'action': 'set',
                                              'key': 'version', 'value': '2.0'})
        self.assertNotIn('released:', self.path.read_text())
        self.assertIn('Finish every requested step', first['completion_guidance'])
        self.assertFalse(self.state.completed)
        request = {'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                            for name in ['read_file', 'terminal', 'frontmatter_edit']],
                   'messages': [{'role': 'system', 'content': 'Operator'},
                                {'role': 'user', 'content': 'Set both version and released.'},
                                {'role': 'tool', 'tool_call_id': 'first-key', 'content': json.dumps(first)}],
                   'temperature': 1, 'top_p': .95, 'max_tokens': 4096,
                   'parallel_tool_calls': False,
                   'tool_choice': {'type': 'function', 'function': {'name': 'frontmatter_edit'}}}
        forwarded = self.adapter.llm_request(request=request, **self.context)['request']
        self.assertEqual(forwarded['tools'], request['tools'])
        self.assertEqual(forwarded['messages'][-1], request['messages'][-1])
        for name in ['temperature', 'top_p', 'max_tokens', 'parallel_tool_calls', 'tool_choice']:
            self.assertEqual(forwarded[name], request[name])
        self.assertIsNone(self.adapter.pre_tool_call('frontmatter_edit', args={}, **self.context))
        second = self.edit('frontmatter_edit', {'path': str(self.path), 'action': 'set',
                                               'key': 'released', 'value': '2026-12-01'})
        self.assertTrue(second['verification']['verified'])
        self.assertTrue(self.path.read_text().endswith('# Release\n\nKeep the body.\n'))
        self.assertIn('released: 2026-12-01', self.path.read_text())

    def test_unchanged_error_foreign_and_nonordinary_results_get_no_completion_claim(self):
        self.path.write_text('---\nversion: stable\n---\n\n# Release\n')
        unchanged = self.edit('frontmatter_edit', {'path': str(self.path), 'action': 'set',
                                                  'key': 'version', 'value': 'stable'})
        self.assertFalse(unchanged['changed'])
        self.assertNotIn('completion_guidance', unchanged)
        failure = self.adapter.tool_execution(tool_name='frontmatter_edit',
            args={'path': str(self.path), 'action': 'set', 'key': 'version', 'value': 'bad'},
            next_call=lambda _: json.dumps({'error': 'refused'}), **self.context)
        self.assertEqual(json.loads(failure), {'error': 'refused'})
        for name, ordinary, sense in [('read_file', True, True),
                                      ('frontmatter_edit', False, True),
                                      ('frontmatter_edit', True, False)]:
            with self.subTest(name=name, ordinary=ordinary, sense=sense):
                self.state.ordinary_coding, self.state.sense_nova = ordinary, sense
                raw = json.dumps({'changed': True, 'path': str(self.path), 'hash': 'a' * 64})
                with patch.object(self.plugin.runner, 'invoke', side_effect=AssertionError('No extra I/O')):
                    result = self.adapter.tool_execution(tool_name=name,
                        args={'path': str(self.path)}, next_call=lambda _: raw, **self.context)
                self.assertEqual(result, raw)


if __name__ == '__main__':
    unittest.main()
