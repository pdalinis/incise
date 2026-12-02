"""Native execution observations cannot invent reads or change returned data."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sensenova_test_plugin_v1 import load_plugin


KEY = 'incise_execution_receipt'


class ExecutionReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-execution-receipt-')
        self.addCleanup(self.tmp.cleanup)
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=[],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='s', task_id='t', turn_id='one', model='sensenova-loop-9b-q8')
        self.prompt = ('First read `guide one.md`, then run pwd, then read handbook.md '
                       'and appendix.md individually. Do not edit any files.')
        self.env = patch.dict(os.environ, {'INCISE_MODEL_FAMILY': ''})
        self.env.start()
        self.addCleanup(self.env.stop)

    def prepare(self, prompt=None, **context):
        ctx = {**self.ctx, **context}
        with patch.object(self.adapter, '_cwd', return_value=self.tmp.name):
            self.adapter.pre_llm_call(user_message=prompt or self.prompt, **ctx)
        return self.adapter._states[self.adapter._key(ctx['session_id'], ctx['task_id'])]

    def read_result(self, start=1, stop=2, total=5, **extra):
        return dict(content='\n'.join(f'{i}|café | text \\ {i}\u2028retained' for i in range(start, stop + 1)),
                    total_lines=total, file_size=151, truncated=stop < total,
                    hint='actual native hint', is_binary=False, is_image=False, **extra)

    def run_tool(self, name, args, value, **context):
        calls = []
        def original(actual_args):
            calls.append(copy.deepcopy(actual_args))
            return value
        out = self.adapter.tool_execution(name, args=args, next_call=original,
                                          **{**self.ctx, **context})
        self.assertEqual(calls, [args])
        return out

    def decoded(self, result):
        return json.loads(result) if isinstance(result, str) else result

    def test_genuine_return_only_preserves_fields_and_cumulative_coverage(self):
        state = self.prepare()
        self.assertEqual(list(state.read_progress.targets.values()),
                         ['guide one.md', 'handbook.md', 'appendix.md'])
        self.assertEqual(state.read_progress.observations, [])
        args = {'path': str(Path(self.tmp.name) / 'guide one.md'), 'limit': 2}
        original = self.read_result()
        original['opaque'] = {'array': [None, True, 3, 'quoted "value"']}
        before = copy.deepcopy(original)
        inside = []
        def native(actual_args):
            inside.append(copy.deepcopy(state.read_progress.observations))
            self.assertEqual(actual_args, args)
            return json.dumps(original, ensure_ascii=False)
        out = json.loads(self.adapter.tool_execution('read_file', args=args, next_call=native, **self.ctx))
        self.assertEqual(inside, [[]])
        receipt = out.pop(KEY)
        self.assertEqual(out, before)
        self.assertEqual(original, before)
        event = receipt['observations'][0]
        self.assertEqual((event['first_line'], event['last_line'], event['total_lines'], event['truncated']),
                         (1, 2, 5, True))
        self.assertEqual(receipt['files_without_read_file_result'], ['handbook.md', 'appendix.md'])
        self.assertEqual(receipt['counts'], {'tracked_markdown_files': 3,
                         'returned_read_file_results': 1, 'returned_terminal_results': 0})
        self.assertNotIn('café', json.dumps(receipt, ensure_ascii=False))
        pwd = {'output': '/real/native/path', 'exit_code': 0, 'error': None}
        out = self.run_tool('terminal', {'command': 'pwd'}, pwd)
        self.assertIsInstance(out, dict)
        self.assertEqual({k: v for k, v in out.items() if k != KEY}, pwd)
        self.assertEqual(out[KEY]['observed_result_count'], 2)
        self.assertEqual(out[KEY]['counts'], {'tracked_markdown_files': 3,
                         'returned_read_file_results': 1, 'returned_terminal_results': 1})
        self.assertEqual(out[KEY]['observations'][-1],
                         {'tool': 'terminal', 'command': 'pwd', 'exit_code': 0, 'error_reported': False})
        self.assertNotIn('/real/native/path', json.dumps(out[KEY]))
        out[KEY]['observations'][0]['last_line'] = 999
        self.assertEqual(state.read_progress.observations[0]['last_line'], 2)

    def test_partial_calls_are_not_merged_into_versioned_complete_read(self):
        self.prepare()
        for first, last in [(1, 2), (3, 5)]:
            out = self.run_tool('read_file', {'path': 'handbook.md', 'offset': first},
                                self.read_result(first, last))
        events = out[KEY]['observations']
        self.assertEqual([(e['first_line'], e['last_line']) for e in events], [(1, 2), (3, 5)])
        self.assertFalse(events[-1]['truncated'])
        self.assertNotIn('verified', out[KEY])
        self.assertNotIn('complete', events[-1])
        self.assertIn('per call', out[KEY]['scope'])
        self.assertEqual(out[KEY]['counts']['returned_read_file_results'], 2)
        self.assertIn('incomplete_reply_contract', out[KEY])

    def test_incomplete_contract_preserves_content_and_does_not_supply_answers(self):
        self.prepare()
        original = self.read_result(start=1, stop=2, total=5)
        original['content'] = '1|Package 7.2 adds a feature.\n2|The earlier release was 7.1.'
        result = self.run_tool('read_file', {'path': 'guide one.md', 'limit': 2}, original)
        self.assertEqual({k: v for k, v in result.items() if k != KEY}, original)
        contract = result[KEY]['incomplete_reply_contract']
        self.assertIn('user requested another format', contract['style'])
        self.assertIn('not a stop instruction', contract['continuation'])
        self.assertIn('otherwise unknown', contract['include'][1])
        self.assertIn('partially read', contract['omit'][1])
        self.assertNotIn('7.2', json.dumps(result[KEY]))
        self.assertNotIn('7.1', json.dumps(result[KEY]))
        self.assertEqual(result[KEY]['files_without_read_file_result'], ['handbook.md', 'appendix.md'])

    def test_last_complete_read_per_source_clears_contract_without_merging_slices(self):
        self.prepare()
        self.run_tool('read_file', {'path': 'guide one.md'}, self.read_result())
        for name in ['guide one.md', 'handbook.md', 'appendix.md']:
            result = self.run_tool('read_file', {'path': name}, self.read_result(1, 5, 5))
        self.assertNotIn('incomplete_reply_contract', result[KEY])
        self.assertEqual(result[KEY]['files_without_read_file_result'], [])
        self.assertEqual(result[KEY]['counts']['returned_read_file_results'], 4)
        self.assertTrue(result[KEY]['observations'][0]['truncated'])
        self.assertNotIn('verified', result[KEY])
        empty = {'content': '', 'total_lines': 0, 'file_size': 0, 'truncated': False,
                 'is_binary': False, 'is_image': False}
        result = self.run_tool('read_file', {'path': 'appendix.md'}, empty)
        self.assertNotIn('incomplete_reply_contract', result[KEY])
        self.assertIsNone(result[KEY]['observations'][-1]['first_line'])

    def test_error_redaction_and_offset_reads_keep_incomplete_contract(self):
        for original, args in [({'error': 'not found', 'not_found': True}, {}),
                               ({'is_binary': True, 'content': ''}, {}),
                               (self.read_result(1, 5, 5, redacted=True), {}),
                               (self.read_result(3, 5, 5), {'offset': 3})]:
            with self.subTest(original=original):
                self.prepare()
                for name in ['guide one.md', 'handbook.md']:
                    self.run_tool('read_file', {'path': name}, self.read_result(1, 5, 5))
                result = self.run_tool('read_file', {'path': 'appendix.md', **args}, original)
                self.assertEqual(result[KEY]['files_without_read_file_result'], [])
                self.assertIn('incomplete_reply_contract', result[KEY])
                self.assertEqual({k: v for k, v in result.items() if k != KEY}, original)

    def test_errors_nontext_and_nonzero_command_remain_actual_observations(self):
        self.prepare()
        for value, status in [({'error': 'Actual not-found error', 'not_found': True}, 'error'),
                              ({'is_binary': True, 'content': ''}, 'non-text')]:
            out = self.run_tool('read_file', {'path': 'appendix.md'}, json.dumps(value))
            out = json.loads(out)
            self.assertEqual({k: v for k, v in out.items() if k != KEY}, value)
            self.assertEqual(out[KEY]['observations'][-1]['status'], status)
        value = {'output': 'actual failure', 'exit_code': 7, 'error': 'native error'}
        out = self.run_tool('terminal', {'command': 'pwd'}, value)
        self.assertEqual(out[KEY]['observations'][-1]['exit_code'], 7)
        self.assertTrue(out[KEY]['observations'][-1]['error_reported'])
        self.assertEqual(out[KEY]['counts'], {'tracked_markdown_files': 3,
                         'returned_read_file_results': 2, 'returned_terminal_results': 1})

    def test_malformed_or_unsupported_results_disable_uncertain_tracking(self):
        invalid = ['not JSON', '[]', {'content': '1|x', 'total_lines': True, 'truncated': False},
                   {'content': '1|x\n3|y', 'total_lines': 3, 'truncated': False},
                   {'content': '1|x', 'total_lines': 0, 'truncated': False},
                   {'content': '1|x', 'total_lines': 3, 'truncated': False},
                   {'content': '1|x', 'total_lines': 1, 'truncated': 'false'},
                   {'content': '1|x', 'total_lines': 1, 'truncated': False, 'redacted': 'unknown'},
                   {'content': '1|x', 'total_lines': 1, 'truncated': False, 'is_binary': 'false'},
                   {'content': '1|x', 'total_lines': 1, 'truncated': False, KEY: {'source': 'other'}},
                   {'content': '1|x', 'total_lines': 1, 'truncated': False, 'opaque': float('nan')},
                   {'content': '1|\ud800', 'total_lines': 1, 'truncated': False},
                   '{"x":' * 1500 + 'null' + '}' * 1500]
        for value in invalid:
            with self.subTest(value=str(value)[:80]):
                state = self.prepare()
                out = self.run_tool('read_file', {'path': 'handbook.md'}, value)
                self.assertIs(out, value)
                self.assertTrue(state.read_progress.disabled)
                self.assertEqual(state.read_progress.observations, [])
                later = {'output': 'actual', 'exit_code': 0}
                self.assertIs(self.run_tool('terminal', {'command': 'pwd'}, later), later)

    def test_async_and_boolean_exit_status_never_become_completed_commands(self):
        for value in [{'running': True, 'session_id': 'async'}, {'exit_code': True, 'output': ''}]:
            state = self.prepare()
            self.assertIs(self.run_tool('terminal', {'command': 'pwd'}, value), value)
            self.assertTrue(state.read_progress.disabled)
            self.assertEqual(state.read_progress.observations, [])

    def test_exception_and_late_turn_results_cannot_invent_progress(self):
        state = self.prepare()
        def fail(_args):
            raise RuntimeError('native failed before return')
        with self.assertRaisesRegex(RuntimeError, 'native failed'):
            self.adapter.tool_execution('read_file', args={'path': 'handbook.md'}, next_call=fail, **self.ctx)
        self.assertEqual(state.read_progress.observations, [])
        original = self.read_result()
        def changed_turn(_args):
            self.prepare(turn_id='two')
            return original
        out = self.adapter.tool_execution('read_file', args={'path': 'handbook.md'},
                                          next_call=changed_turn, **self.ctx)
        self.assertIs(out, original)
        self.assertEqual(state.read_progress.observations, [])
        current = self.adapter._states[self.adapter._key('s', 't')]
        self.assertEqual(current.read_progress.observations, [])
        self.assertIs(self.run_tool('read_file', {'path': 'handbook.md'}, original), original)
        self.assertEqual(current.read_progress.observations, [])

    def test_session_task_reset_and_end_keep_results_isolated(self):
        one = self.prepare()
        two = self.prepare(session_id='other')
        three = self.prepare(task_id='other')
        self.run_tool('read_file', {'path': 'handbook.md'}, self.read_result())
        self.assertEqual(len(one.read_progress.observations), 1)
        self.assertEqual(two.read_progress.observations, [])
        self.assertEqual(three.read_progress.observations, [])
        replacement = self.prepare()
        self.assertEqual(replacement.read_progress.observations, [])
        self.adapter.on_session_end(session_id='s')
        value = self.read_result()
        self.assertIs(self.run_tool('read_file', {'path': 'handbook.md'}, value), value)

    def test_inactive_models_policies_and_unrecognized_calls_keep_exact_result(self):
        for prompt, model in [(self.prompt, 'inkling'), (self.prompt, 'gemma'),
                              ('Read handbook.md. Do not edit any files.', self.ctx['model']),
                              ('Ask me for approval before editing handbook.md.', self.ctx['model']),
                              ('Read handbook.md and appendix.md.', self.ctx['model'])]:
            state = self.prepare(prompt, model=model)
            self.assertIsNone(state.read_progress)
            value = ' {"content":"actual", "error": null}  '
            self.assertIs(self.run_tool('read_file', {'path': 'handbook.md'}, value, model=model), value)
        self.prepare()
        value = self.read_result()
        self.assertIs(self.run_tool('read_file', {'path': 'unrequested.md'}, value), value)
        self.assertTrue(self.adapter._states[self.adapter._key('s', 't')].read_progress.disabled)
        self.assertIs(self.run_tool('search_files', {'pattern': 'x'}, value), value)

    def test_literal_data_and_aliases_do_not_become_read_targets(self):
        factory = self.plugin.safe_routed.ReadProgress.for_request
        classify = self.plugin.safe_routed.request_policy.classify
        for prompt in ['Read handbook.md, then read ./handbook.md. Do not edit any files.',
                       'Read handbook.md, then report "read hidden.md". Do not edit any files.',
                       'Read handbook.md, then inspect code: ```read hidden.md```. Do not edit any files.',
                       'Read handbook.md, then read file.md.backup. Do not edit any files.',
                       'First read a.md, then read ' + ', '.join(f'x{i}.md' for i in range(9)) + '. Do not edit any files.']:
            self.assertIsNone(factory(prompt, self.tmp.name, classify(prompt)), prompt)

    def test_bounds_disable_without_emitting_dropped_or_mutable_observations(self):
        state = self.prepare()
        for _ in range(32):
            out = self.run_tool('terminal', {'command': 'pwd'}, {'exit_code': 0, 'output': 'actual'})
        self.assertEqual(out[KEY]['observed_result_count'], 32)
        value = {'exit_code': 0, 'output': 'actual'}
        self.assertIs(self.run_tool('terminal', {'command': 'pwd'}, value), value)
        self.assertTrue(state.read_progress.disabled)
        self.assertEqual(len(state.read_progress.observations), 32)

    def test_empty_and_clamped_reads_preserve_native_flags_without_snapshot_claims(self):
        self.prepare()
        value = {'content': '', 'file_size': 0, 'total_lines': 0, 'truncated': False}
        out = self.run_tool('read_file', {'path': 'appendix.md'}, value)
        event = out[KEY]['observations'][-1]
        self.assertIsNone(event['first_line'])
        self.assertIsNone(event['last_line'])
        self.assertEqual(event['total_lines'], 0)
        value = self.read_result(1, 5, truncated_lines=True, redacted=True)
        out = self.run_tool('read_file', {'path': 'handbook.md'}, value)
        event = out[KEY]['observations'][-1]
        self.assertTrue(event['truncated_lines'])
        self.assertTrue(event['redacted'])
        self.assertNotIn('verified', event)
        self.assertNotIn('complete', event)
        self.assertEqual({k: v for k, v in out.items() if k != KEY}, value)

    def test_receipt_byte_limit_disables_before_emitting_an_oversized_snapshot(self):
        state = self.prepare()
        command = 'ls ' + 'x' * 500
        emitted = 0
        for _ in range(32):
            value = {'exit_code': 0, 'output': 'native'}
            out = self.run_tool('terminal', {'command': command}, value)
            if out is value:
                break
            self.assertLessEqual(len(json.dumps(out[KEY], ensure_ascii=False).encode()), 16384)
            emitted += 1
        self.assertTrue(state.read_progress.disabled)
        self.assertLess(emitted, 32)
        self.assertEqual(len(state.read_progress.observations), emitted)


if __name__ == '__main__':
    unittest.main()
