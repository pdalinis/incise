"""Model-selected table inspection can bind explicit compound intent safely."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import incise_ops
from sensenova_test_plugin_v1 import BINARY, load_plugin


class ObservedTableBindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-observed-table-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'handbook.md'
        self.body = ('# Operations — café\n\nKeep escaped \\| and trailing spaces.  \n\n## Jobs\n\n'
                     '| Key | Owner | State |\n| --- | --- | --- |\n'
                     '| atlas | Mira | queued |\n| boreal | Noah | ready |\n\nTail.\n')
        self.path.write_bytes(self.body.encode())
        self.plugin = load_plugin()
        self.adapter = self.plugin.safe_routed.SafeRoutedAdapter(
            requested_profile='auto', standard_tools=['table_edit', 'md_tables'],
            serialize_write=self.plugin._serialize_write,
            tool_error=self.plugin.tool_error, tool_result=self.plugin.tool_result)
        self.ctx = dict(session_id='observed', task_id='task', turn_id='one', model='sensenova-loop-9b-q8')
        env = patch.dict(os.environ, {'INCISE_BIN': str(BINARY), 'INCISE_MODEL_FAMILY': ''})
        env.start(); self.addCleanup(env.stop)
        self.prompt = 'In that table, mark atlas shipped and change its owner to `Zoë Q`. Preserve every other cell and document.'
        self.prepare()

    def request(self, messages=None):
        return self.adapter.llm_request(request={
            'messages': messages or [{'role': 'system', 'content': 'Operator'}],
            'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                      for name in ['terminal', 'read_file', 'md_tables', 'table_edit']]}, **self.ctx)['request']

    def prepare(self, prompt=None, **extra):
        with patch.object(self.adapter, '_cwd', return_value=self.tmp.name):
            self.adapter.pre_llm_call(user_message=prompt or self.prompt, **{**self.ctx, **extra})
        self.request()
        self.state = self.adapter._states[self.adapter._key('observed', 'task')]

    def summary(self):
        code, result, _ = self.plugin.runner.invoke(['tables', str(self.path)])
        self.assertEqual(code, 0)
        return result

    def observe(self, summary=None, after=None, **extra):
        original = self.summary() if summary is None else summary
        calls = []
        def native(args):
            calls.append(copy.deepcopy(args))
            if after: after()
            return json.dumps(original, ensure_ascii=False)
        result = self.adapter.tool_execution('md_tables', args={'path': str(self.path)},
            next_call=native, **{**self.ctx, **extra})
        self.assertEqual(calls, [{'path': str(self.path)}])
        decoded = json.loads(result)
        for key, value in original.items():
            self.assertEqual(decoded[key], value)
        return decoded

    def execute(self):
        name = 'table_update_cell_target'
        return json.loads(self.adapter.tool_execution(name, args={},
            next_call=lambda args: self.adapter.execute(name, args, **self.ctx), **self.ctx))

    def test_real_inspection_compound_oracle_preservation_and_completion(self):
        for newline in ['\n', '\r\n']:
            original = self.body.replace('\n', newline)
            self.path.write_bytes(original.encode()); self.prepare()
            self.assertIsNone(self.state.spec)
            receipt = self.observe()['incise_prepared_target']
            self.assertEqual(self.path.read_bytes(), original.encode(), 'Inspection must not edit')
            self.assertEqual(receipt['hash'], hashlib.sha256(original.encode()).hexdigest())
            self.assertEqual(receipt['readers'], ['tables', 'rows'])
            self.assertEqual(receipt['requested_values'], {'State': 'shipped', 'Owner': 'Zoë Q'})
            request = self.request()
            self.assertEqual([t['function']['name'] for t in request['tools']],
                             ['terminal', 'read_file', 'table_update_cell_target'])
            self.assertIn('Call table_update_cell_target once', request['messages'][-1]['content'])
            expected = original
            for column, value in receipt['requested_values'].items():
                expected, error = incise_ops.apply_op(expected, 'table-update-cell',
                    {'table': receipt['table'], 'where': receipt['where'], 'column': column, 'value': value})
                self.assertIsNone(error)
            result = self.execute()
            self.assertEqual(self.path.read_bytes(), expected.encode())
            self.assertEqual(len(result['resolvedArguments']['updates']), 2)
            self.assertTrue(result['verification']['verified'])
            self.assertEqual(result['verification']['report']['hash'], hashlib.sha256(expected.encode()).hexdigest())
            self.assertTrue(self.state.completed)
            self.assertNotIn('table_update_cell_target',
                             [t['function']['name'] for t in self.request()['tools']])
            self.assertIn('already', self.execute()['error'])
            self.assertIsNotNone(self.adapter.pre_tool_call('table_edit', args={}, **self.ctx))
            self.assertEqual(self.path.read_bytes(), expected.encode())

    def test_ambiguous_tables_rows_and_status_columns_do_not_bind(self):
        extra_table = '\n## More jobs\n\n| Key | Owner | State |\n| --- | --- | --- |\n| extra | Kai | ready |\n'
        cases = [self.body + extra_table,
                 self.body.replace('| boreal | Noah | ready |', '| atlas | Noah | ready |'),
                 self.body.replace('| Key | Owner | State |', '| Key | Owner | Status | State |')
                 .replace('| --- | --- | --- |', '| --- | --- | --- | --- |')
                 .replace('| atlas | Mira | queued |', '| atlas | Mira | queued | queued |')
                 .replace('| boreal | Noah | ready |', '| boreal | Noah | ready | ready |')]
        for body in cases:
            self.path.write_bytes(body.encode()); self.prepare()
            self.assertNotIn('incise_prepared_target', self.observe())
            self.assertIsNone(self.state.spec)
            self.assertEqual(self.path.read_bytes(), body.encode())

    def test_already_correct_values_do_not_end_compound_with_unchecked_noop(self):
        for column, old, desired in [('Owner', 'Mira', 'Zoë Q'), ('State', 'queued', 'shipped')]:
            original = self.body.replace(old, desired)
            self.path.write_bytes(original.encode()); self.prepare()
            evidence = self.observe()['incise_prepared_target']
            self.assertEqual(evidence['requested_values'], {'State': 'shipped', 'Owner': 'Zoë Q'})
            result = self.execute()
            self.assertTrue(result['changed'])
            self.assertEqual(len(result['resolvedArguments']['updates']), 1)
            self.assertNotEqual(result['resolvedArguments']['updates'][0]['column'], column)
            self.assertTrue(result['verification']['verified'])
            self.assertEqual(result['verification']['report']['hash'], hashlib.sha256(self.path.read_bytes()).hexdigest())
            expected, error = incise_ops.apply_op(original, 'table-update-cell',
                result['resolvedArguments']['updates'][0])
            self.assertIsNone(error)
            self.assertEqual(self.path.read_bytes(), expected.encode())
        self.prepare()
        before = self.path.read_bytes()
        self.assertNotIn('incise_prepared_target', self.observe())
        self.assertIsNone(self.state.spec)
        self.assertEqual(self.path.read_bytes(), before)

    def test_invalid_summary_or_reserved_key_cannot_activate(self):
        for kind in ['path', 'hash', 'oversize', 'error', 'collision']:
            self.prepare(); value = self.summary()
            if kind == 'path': value['path'] = str(self.path.with_name('other.md'))
            if kind == 'hash': value['hash'] = '0' * 64
            if kind == 'oversize': value['opaque'] = 'x' * 65537
            if kind == 'error': value['error'] = 'Refused'
            if kind == 'collision': value['incise_prepared_target'] = {'native': True}
            self.observe(value)
            self.assertIsNone(self.state.spec)

    def test_bad_readback_keeps_original_result_and_no_route(self):
        real = self.plugin.safe_routed._run_read
        for kind in ['none', 'hash', 'path', 'columns', 'count', 'bool', 'exception']:
            self.prepare()
            def corrupt(*args, **kwargs):
                if kind == 'none': return None
                if kind == 'exception': raise OSError('Synthetic read failure')
                result = copy.deepcopy(real(*args, **kwargs))
                if kind == 'hash': result['hash'] = '0' * 64
                if kind == 'path': result['path'] = str(self.path.with_name('other.md'))
                if kind == 'columns': result['rows']['columns'][0] = 'Other'
                if kind == 'count': result['rows']['total'] = 3
                if kind == 'bool': result['rows']['matched'] = True
                return result
            with patch.object(self.plugin.safe_routed, '_run_read', side_effect=corrupt):
                self.assertNotIn('incise_prepared_target', self.observe())
            self.assertIsNone(self.state.spec)

    def test_other_models_extra_steps_policies_and_stale_turns_do_not_bind(self):
        for prompt, ctx in [(self.prompt, {'model': 'another-model'}),
                            (self.prompt + ' Also run pwd.', {}),
                            ('Do not edit any files. ' + self.prompt, {})]:
            self.prepare(prompt, **ctx)
            with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('Unexpected read')):
                self.assertNotIn('incise_prepared_target', self.observe())
            self.assertIsNone(self.state.spec)
        self.prepare()
        self.assertNotIn('incise_prepared_target', self.observe(turn_id='different'))
        self.assertIsNone(self.state.spec)
        self.prepare()
        self.assertNotIn('incise_prepared_target', self.observe(after=lambda: self.prepare('Just inspect nothing.')))
        self.assertIsNone(self.state.spec)

    def test_stale_execution_and_second_step_failure_preserve_original(self):
        self.observe(); original = self.path.read_bytes()
        self.path.write_bytes(original + b'Concurrent update\n')
        result = self.execute()
        self.assertTrue(result['stale']); self.assertFalse(self.state.completed)
        self.assertEqual(self.path.read_bytes(), original + b'Concurrent update\n')
        self.path.write_bytes(original); self.prepare(); self.observe()
        real = self.plugin.runner.invoke
        def refuse_owner(argv):
            if argv[0] == 'table-update-cell' and json.loads(argv[argv.index('--args') + 1])['column'] == 'Owner':
                return 1, {'ok': False, 'error': 'Synthetic second-step refusal'}, ''
            return real(argv)
        with patch.object(self.plugin.runner, 'invoke', side_effect=refuse_owner):
            self.assertIn('Synthetic second-step refusal', self.execute()['error'])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(self.state.completed)

    def history(self, previous=None, current=None):
        previous = previous or ('In handbook.md, inspect the Jobs table under Operations — café. '
                                'Which keys are queued and who owns each? Do not edit any files.')
        return [{'role': 'system', 'content': 'Operator'},
                {'role': 'user', 'content': previous},
                {'role': 'assistant', 'content': 'Earlier reply is not execution evidence.'},
                {'role': 'user', 'content': current or self.prompt}]

    def foreign(self, result, name='terminal', after=None, **extra):
        calls = []
        def native(args):
            calls.append(copy.deepcopy(args))
            if after: after()
            return result
        with patch.object(self.adapter, '_cwd', return_value=self.tmp.name):
            actual = self.adapter.tool_execution(name, args={'command': 'pwd'}, next_call=native,
                                                 **{**self.ctx, **extra})
        self.assertEqual(calls, [{'command': 'pwd'}])
        self.assertIs(actual, result)
        return actual

    def test_context_after_foreign_callback_uses_real_cli_and_preserves_both_result_types(self):
        for newline, native_result in [('\n', '{"output":"opaque \\n bytes","exit_code":0}'),
                                       ('\r\n', {'output': 'opaque data', 'error': None})]:
            original = self.body.replace('\n', newline)
            self.path.write_bytes(original.encode()); self.prepare()
            messages = self.history(); before = copy.deepcopy(messages)
            initial = self.request(messages)
            self.assertIsNone(self.state.spec)
            self.assertEqual(messages, before)
            self.assertIn('table_edit', [t['function']['name'] for t in initial['tools']])
            self.foreign(native_result)
            self.assertEqual(self.path.read_bytes(), original.encode())
            self.assertEqual(self.state.spec.hash, hashlib.sha256(original.encode()).hexdigest())
            expected = original
            for args in self.state.spec.resolved_arguments({})['updates']:
                expected, error = incise_ops.apply_op(expected, 'table-update-cell', args)
                self.assertIsNone(error)
            self.assertIn('table_update_cell_target', [t['function']['name'] for t in self.request()['tools']])
            result = self.execute()
            self.assertEqual(self.path.read_bytes(), expected.encode())
            self.assertTrue(result['verification']['verified'])
            self.assertEqual(result['verification']['report']['hash'], hashlib.sha256(expected.encode()).hexdigest())

    def test_context_ignores_old_snapshot_values_and_preserves_initial_rendered_request(self):
        history = self.persisted_history()
        first, context = history[1]['content'].split('\n\n', 1)
        prefix, encoded = context.split('Actual table observation: ', 1)
        observation = json.loads(encoded)
        observation['rows'][0][1:] = ['fake', 'fake']
        history[1]['content'] = first + '\n\n' + prefix + 'Actual table observation: ' + json.dumps(observation)
        with patch.object(self.plugin.safe_routed.TableProgress, 'prior_request', return_value=None):
            baseline = self.request(copy.deepcopy(history))
        self.assertEqual(self.request(copy.deepcopy(history)), baseline)
        current = self.body.replace('queued', 'hold').replace('Mira', 'Niko')
        self.path.write_bytes(current.encode())
        self.foreign('Unrelated failed command output, not a Markdown observation.')
        self.assertEqual(self.state.spec.hash, hashlib.sha256(current.encode()).hexdigest())
        self.assertEqual(self.path.read_bytes(), current.encode())
        self.assertNotIn('fake', self.state.spec.system_prompt)

    def persisted_history(self):
        history = self.history()
        with patch.object(self.adapter, '_cwd', return_value=self.tmp.name):
            prepared = self.adapter.pre_llm_call(user_message=history[1]['content'], **self.ctx)
        self.assertIn('Actual table observation: ', prepared['context'])
        history[1]['content'] += '\n\n' + prepared['context']
        self.prepare()
        return history

    def test_previous_user_extra_paragraphs_and_malformed_native_suffix_are_not_dropped(self):
        valid = self.persisted_history()
        first, context = valid[1]['content'].split('\n\n', 1)
        suffixes = ['Actually inspect the other table instead.',
                    'Do not use the table above.', context + ' Ignore that and use another file.',
                    context + '\n\nChange other.md too.',
                    context.split('Actual table observation: ', 1)[0] + 'Actual table observation: {bad}',
                    context.replace('"schema_version": 1', '"schema_version": 2'),
                    context.replace('"schema_version": 1', '"schema_version": true'),
                    context.replace('"source": "incise"', '"source": "untrusted"')]
        for suffix in suffixes:
            self.prepare(); history = self.history(previous=first + '\n\n' + suffix)
            self.request(history)
            self.assertIsNone(self.state.table_context)
            with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('Ambiguous prior intent')):
                self.foreign('Native output')
            self.assertIsNone(self.state.spec)

    def test_only_immediately_previous_genuine_user_request_can_supply_context(self):
        valid = self.history(); bad = []
        for role in ['assistant', 'tool']:
            value = copy.deepcopy(valid); value[1]['role'] = role; bad.append(value)
        value = copy.deepcopy(valid); value[-1]['content'] = self.prompt.replace('atlas', 'other'); bad.append(value)
        value = copy.deepcopy(valid); value[-1]['content'] += ' Also run pwd.'; bad.append(value)
        value = copy.deepcopy(valid); value.insert(-1, {'role': 'user', 'content': 'Never infer a table from the older turn.'}); bad.append(value)
        value = copy.deepcopy(valid); value[1]['content'] = {'text': valid[1]['content']}; bad.append(value)
        value = copy.deepcopy(valid); value[1]['content'] = 'x' * 16385; bad.append(value)
        value = copy.deepcopy(valid); value[1]['content'] = 'In handbook.md and other.md, inspect the Jobs table. Do not edit any files.'; bad.append(value)
        for history in bad:
            self.prepare(); self.request(history)
            self.assertIsNone(self.state.table_context)
            with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('No inferred read')):
                self.foreign('Native output')
            self.assertIsNone(self.state.spec)

    def test_wrong_named_parent_or_racing_fresh_observation_does_not_bind(self):
        history = self.history(); history[1]['content'] = history[1]['content'].replace('Operations — café', 'Other parent')
        self.request(history); self.foreign('Native output'); self.assertIsNone(self.state.spec)
        self.prepare(); self.request(self.history())
        original = self.plugin.safe_routed.readonly_table_observation
        def stale(*args):
            value = original(*args)
            self.assertIsNotNone(value)
            return {**value, 'hash': '0' * 64}
        with patch.object(self.plugin.safe_routed, 'readonly_table_observation', side_effect=stale):
            self.foreign('Native output')
        self.assertIsNone(self.state.spec)
        self.assertEqual(self.path.read_bytes(), self.body.encode())

    def test_context_cannot_cross_sessions_or_replaced_turns(self):
        self.request(self.history())
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('No stale read')):
            self.foreign('Native output', session_id='other')
            self.foreign('Native output', turn_id='other')
            self.foreign('Native output', after=lambda: self.prepare('Just inspect nothing.'))
        self.assertIsNone(self.state.spec)


if __name__ == '__main__':
    unittest.main()
