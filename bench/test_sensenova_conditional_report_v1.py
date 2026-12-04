"""A completed observation must not receive a stale unverified-state assertion."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_test_plugin_v1 import load_plugin
from sensenova_conditional_reach_v1 import load


class ConditionalReportTests(unittest.TestCase):
    def test_reach_loader_leaves_the_compared_directory_byte_exact(self):
        with tempfile.TemporaryDirectory(prefix='incise-readonly-comparison-') as directory:
            path = Path(directory) / 'policy.py'
            source = b'VALUE = 3\n'
            path.write_bytes(source)
            module = load('conditional_readonly_comparison', path)
            self.assertEqual(module.VALUE, 3)
            self.assertEqual(path.read_bytes(), source)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_real_read_keeps_mutation_veto_without_contradicting_its_observation(self):
        plugin = load_plugin()
        adapter = plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit', 'md_lists'],
            serialize_write=plugin._serialize_write,
            tool_error=plugin.tool_error, tool_result=plugin.tool_result)
        context = dict(session_id='conditional', task_id='task', turn_id='turn',
                       model='sensenova-loop-9b-q8')
        prompt = ('Ensure that task appears exactly once. If it is already there, '
                  'leave the file unchanged and report that.')
        request = {'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                            for name in ['read_file', 'terminal', 'search_files', 'list_edit', 'md_lists']],
                   'messages': [{'role': 'system', 'content': 'Operator'},
                                {'role': 'user', 'content': prompt}],
                   'temperature': 1, 'top_p': .95, 'max_tokens': 4096,
                   'parallel_tool_calls': False,
                   'tool_choice': {'type': 'function', 'function': {'name': 'search_files'}}}
        adapter.pre_llm_call(user_message=prompt, **context)
        first = adapter.llm_request(request=copy.deepcopy(request), **context)['request']
        with tempfile.TemporaryDirectory(prefix='incise-conditional-report-') as directory:
            path = Path(directory) / 'tasks.md'
            original = '# Work\n\n- [ ] check build cache\n- [ ] check links\n'
            path.write_text(original)
            args = {'action': 'add-item', 'path': str(path),
                    'list': {'heading': 'Work'}, 'text': 'unexpected task'}
            self.assertEqual(adapter.pre_tool_call('list_edit', args=args, **context)['action'], 'block')
            self.assertIsNone(adapter.pre_tool_call('search_files', args={'path': str(path)}, **context))
            calls = []
            def actual_read(arguments):
                calls.append(arguments)
                return json.dumps({'total_count': path.read_text().count('check build cache')})
            search_args = {'path': str(path), 'pattern': 'check build cache', 'output_mode': 'count'}
            observed = adapter.tool_execution(tool_name='search_files', args=search_args,
                                              next_call=actual_read, **context)
            self.assertEqual(json.loads(observed), {'total_count': 1})
            self.assertEqual(calls, [search_args])
            resumed = copy.deepcopy(request)
            resumed['messages'] += [
                {'role': 'assistant', 'content': '', 'tool_calls': [{'id': 'actual-read',
                 'type': 'function', 'function': {'name': 'search_files', 'arguments': json.dumps(search_args)}}]},
                {'role': 'tool', 'tool_call_id': 'actual-read', 'content': observed}]
            final = adapter.llm_request(request=resumed, **context)['request']
            self.assertEqual(final['tools'], first['tools'])
            # The declaration stays stable while the execution veto below remains active.
            self.assertIn('list_edit', [t['function']['name'] for t in final['tools']])
            self.assertEqual(final['messages'][-2], resumed['messages'][-1])
            self.assertNotIn('has not been verified', final['messages'][-1]['content'])
            self.assertIn('If recorded results', final['messages'][-1]['content'])
            self.assertEqual(sum(m.get('content') == prompt for m in final['messages']), 1)
            for key in ['temperature', 'top_p', 'max_tokens', 'parallel_tool_calls', 'tool_choice']:
                self.assertEqual(final[key], request[key])
            self.assertEqual(adapter.pre_tool_call('list_edit', args=args, **context)['action'], 'block')
            self.assertEqual(path.read_text(), original)

    def test_other_model_has_no_conditional_policy_or_mutation_veto(self):
        plugin = load_plugin()
        adapter = plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['list_edit'],
            serialize_write=plugin._serialize_write,
            tool_error=plugin.tool_error, tool_result=plugin.tool_result)
        context = dict(session_id='other', task_id='task', turn_id='turn', model='unknown-model')
        adapter.pre_llm_call(user_message='If it is already there, leave the file unchanged.', **context)
        state = adapter._states[adapter._key('other', 'task')]
        self.assertIsNone(state.policy)
        self.assertIsNone(adapter.pre_tool_call('list_edit', args={}, **context))


if __name__ == '__main__':
    unittest.main()
