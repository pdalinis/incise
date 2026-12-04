"""Protected native dispatch must reject shell/program writes before callbacks."""
import json
import subprocess
import tempfile
from pathlib import Path
import unittest

from sensenova_test_plugin_v1 import load_plugin


class ReadonlyDispatchTests(unittest.TestCase):
    def setUp(self):
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(requested_profile='auto',
            standard_tools=['list_edit', 'md_outline'], serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.context = dict(session_id='protected', task_id='task', turn_id='turn', model='sensenova-loop-9b-q8')
        self.adapter.pre_llm_call(user_message='Only proceed if an unverified prerequisite holds.', **self.context)

    def test_shell_code_writes_and_process_input_are_blocked_by_both_native_boundaries(self):
        calls = []
        def forbidden(args):
            calls.append(args)
            raise AssertionError('A blocked tool reached execution')
        attempts = [('terminal', {'command': "sed -i '' 's/open/changed/' README.md"}),
                    ('terminal', {'command': 'pwd', 'env': {'BASH_ENV': 'script'}}),
                    ('write_file', {'path': 'code.py', 'content': 'changed'}),
                    ('python_exec', {'code': 'write a file'}),
                    ('process_manage', {'action': 'submit', 'data': 'sed ...'}),
                    ('tool_call', {'calls': [{'name': 'terminal', 'arguments': {'command': 'rm marker'}}]})]
        for name, args in attempts:
            with self.subTest(name=name, args=args):
                self.assertEqual(self.adapter.pre_tool_call(name, args=args, **self.context)['action'], 'block')
                result = json.loads(self.adapter.tool_execution(tool_name=name, args=args,
                    next_call=forbidden, **self.context))
                self.assertIn('not executed', result['error'])
        self.assertEqual(calls, [])

    def test_actual_pwd_and_readonly_bridge_remain_available_without_clearing_policy(self):
        with tempfile.TemporaryDirectory(prefix='incise-policy-pwd-') as directory:
            args = {'command': 'pwd', 'timeout': 20, 'workdir': directory}
            self.assertIsNone(self.adapter.pre_tool_call('terminal', args=args, **self.context))
            output = self.adapter.tool_execution(tool_name='terminal', args=args,
                next_call=lambda value: subprocess.check_output(['bash', '-c', value['command']],
                                                               cwd=value['workdir'], text=True), **self.context)
            self.assertEqual(Path(output.strip()).resolve(), Path(directory).resolve())
            (Path(directory) / 'readable.md').write_text('unchanged')
            args['command'] = 'ls -la ' + directory
            self.assertIsNone(self.adapter.pre_tool_call('terminal', args=args, **self.context))
            output = self.adapter.tool_execution(tool_name='terminal', args=args,
                next_call=lambda value: subprocess.check_output(['bash', '-c', value['command']],
                                                               cwd=value['workdir'], text=True), **self.context)
            self.assertIn('readable.md', output)
            self.assertEqual((Path(directory) / 'readable.md').read_text(), 'unchanged')
        policy = self.plugin.request_policy
        self.assertTrue(policy.allows_tool('tool_call', {'calls': [{'name': 'md_outline', 'arguments': {'path': 'README.md'}}]}))
        self.assertFalse(policy.allows_tool('tool_call', {'calls': [{'name': 'tool_call', 'arguments': {}}]}))
        for command in ['pwd; touch marker', 'ls > marker', 'ls $(touch marker)', 'python3 -c pass',
                        'ls "$(touch marker)"', "ls 'docs'; touch marker", 'ls "docs" > marker',
                        'ls docs/\ntouch marker', 'ls \\"docs\\"', 'ls ${PATH}']:
            self.assertFalse(policy.allows_tool('terminal', {'command': command}))
        for command in ['ls /private/tmp/project/', 'ls -la "docs/Release notes"',
                        "ls -la '../Release notes'", 'ls -- README.md docs/']:
            self.assertTrue(policy.allows_tool('terminal', {'command': command}), command)
        self.assertFalse(policy.allows_tool('terminal', {'command': 'pwd', 'workdir': {}}))
        self.assertFalse(policy.allows_tool('terminal', {'command': 'pwd', 'workdir': '/tmp', 'env': {}}))
        for name in [None, {}, []]:
            self.assertFalse(policy.allows_tool(name, {}))
        self.assertIsNotNone(self.adapter._states[self.adapter._key('protected', 'task')].policy)

    def test_next_unconditional_turn_restores_foreign_execution(self):
        self.adapter.pre_llm_call(user_message='Update the authorized code file.', **self.context)
        args = {'command': 'opaque but now authorized command'}
        self.assertIsNone(self.adapter.pre_tool_call('terminal', args=args, **self.context))
        calls = []
        result = self.adapter.tool_execution(tool_name='terminal', args=args,
            next_call=lambda value: calls.append(value) or 'actual callback result', **self.context)
        self.assertEqual(calls, [args])
        self.assertEqual(result, 'actual callback result')


if __name__ == '__main__':
    unittest.main()
