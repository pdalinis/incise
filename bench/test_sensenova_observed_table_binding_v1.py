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

    def request(self, messages=None, **options):
        return self.adapter.llm_request(request={
            'messages': messages or [{'role': 'system', 'content': 'Operator'}],
            'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                      for name in ['terminal', 'read_file', 'md_tables', 'table_edit']],
            **options}, **self.ctx)['request']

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
            progress = result['incise_edit_progress']
            self.assertEqual(progress['readers'], ['rows'])
            self.assertEqual(progress['hash'], result['hash'])
            self.assertEqual(progress['observed_values'], {'State': 'shipped', 'Owner': 'Zoë Q'})
            self.assertEqual(progress['requested_values'], progress['observed_values'])
            self.assertTrue(progress['complete']); self.assertEqual(progress['remaining'], [])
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

    def test_completed_check_survives_rejected_repeat_without_changing_controls(self):
        self.observe()
        result = self.execute()
        before = self.path.read_bytes()
        refusal = self.adapter.pre_tool_call('patch', args={'path': str(self.path)}, **self.ctx)
        self.assertEqual(refusal, {'action': 'block', 'message':
            'The requested Incise operation already completed. Report its actual result; '
            'no further Markdown mutation is permitted this turn.'})
        forwarded = self.request(temperature=.42, max_tokens=4096, tool_choice='none')
        self.assertEqual([t['function']['name'] for t in forwarded['tools']], ['terminal', 'read_file'])
        for key, value in [('temperature', .42), ('max_tokens', 4096), ('tool_choice', 'none')]:
            self.assertEqual(forwarded[key], value)
        facts = json.loads(forwarded['messages'][-1]['content'].split('Check facts: ', 1)[1])
        report = result['verification']['report']
        self.assertEqual(facts['hash'], hashlib.sha256(before).hexdigest())
        self.assertEqual(facts['status'], report['status'])
        self.assertEqual(facts['finding_count'], len(report['findings']))
        self.assertEqual(sum(f['count'] for f in facts['findings']), len(report['findings']))
        self.assertEqual(self.path.read_bytes(), before)

    def test_midturn_completion_retains_six_unrelated_info_findings(self):
        extras = ''.join('\n## Unrelated alignment ' + str(i) + '\n\n'
                         '| A | Long |\n| --- | --- |\n| x | y |\n' for i in range(6))
        aligned = self.body.replace(
            '| Key | Owner | State |\n| --- | --- | --- |\n'
            '| atlas | Mira | queued |\n| boreal | Noah | ready |',
            '| Key    | Owner | State  |\n| ------ | ----- | ------ |\n'
            '| atlas  | Mira  | queued |\n| boreal | Noah  | ready  |')
        self.path.write_bytes((aligned + extras).encode())
        self.prepare()
        self.request(self.history())
        self.foreign(json.dumps({'output': self.tmp.name, 'exit_code': 0}))
        result = self.execute()
        report = result['verification']['report']
        self.assertEqual(report['status'], 'info')
        self.assertEqual(len(report['findings']), 6)
        self.assertTrue(self.path.read_text().endswith(extras))
        self.assertIsNotNone(self.adapter.pre_tool_call('patch', args={'path': str(self.path)}, **self.ctx))
        facts = json.loads(self.request()['messages'][-1]['content'].split('Check facts: ', 1)[1])
        self.assertEqual(facts['status'], 'info')
        self.assertEqual(facts['finding_count'], 6)
        self.assertEqual(facts['findings'], [{'code': 'table.ragged_alignment',
            'severity': 'info', 'repair_class': 'explicit', 'count': 6}])
        self.assertEqual(facts['observed_edit'], result['incise_edit_progress'])
        self.assertEqual(facts['observed_edit']['hash'], report['hash'])
        self.assertTrue(facts['observed_edit']['complete'])

    def test_prepared_readback_uses_actual_observed_values_instead_of_arguments(self):
        self.observe()
        real = self.plugin.safe_routed._run_read
        def different_row(operation, *args, **kwargs):
            value = copy.deepcopy(real(operation, *args, **kwargs))
            if operation == 'rows':
                columns = value['rows']['columns']
                for row in value['rows']['rows']:
                    if row[columns.index('Key')] == 'atlas':
                        row[columns.index('State')] = 'still queued'
            return value
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=different_row):
            result = self.execute()
        progress = result['incise_edit_progress']
        self.assertEqual(progress['requested_values']['State'], 'shipped')
        self.assertEqual(progress['observed_values']['State'], 'still queued')
        self.assertFalse(progress['complete'])
        self.assertEqual(progress['remaining'], [{'column': 'State', 'value': 'shipped'}])

    def test_prepared_readback_rejects_stale_partial_wrong_path_and_oversized_reports(self):
        real = self.plugin.safe_routed._run_read
        for operation, fault in [('tables', 'hash'), ('tables', 'path'),
                                 ('rows', 'hash'), ('rows', 'path'),
                                 ('rows', 'partial'), ('rows', 'oversize')]:
            self.path.write_bytes(self.body.encode()); self.prepare(); self.observe()
            def corrupt(op, *args, **kwargs):
                value = copy.deepcopy(real(op, *args, **kwargs))
                if op == operation:
                    if fault == 'hash': value['hash'] = '0' * 64
                    elif fault == 'path': value['path'] = str(self.path.with_name('other.md'))
                    elif fault == 'partial': value['rows']['total'] += 1
                    else: value['opaque'] = 'x' * 65537
                return value
            with patch.object(self.plugin.safe_routed, '_run_read', side_effect=corrupt):
                result = self.execute()
            self.assertNotIn('incise_edit_progress', result, (operation, fault))
            self.assertNotIn('observed_edit', self.state.completed_check or {})

    def test_reserved_progress_is_not_accepted_as_host_readback(self):
        self.observe()
        name = 'table_update_cell_target'
        def native(args):
            result = json.loads(self.adapter.execute(name, args, **self.ctx))
            result['incise_edit_progress'] = {'source': 'incise', 'complete': True,
                'observed_values': {'Owner': 'Invented'}}
            return json.dumps(result)
        result = json.loads(self.adapter.tool_execution(name, args={}, next_call=native, **self.ctx))
        self.assertEqual(result['incise_edit_progress']['observed_values'], {'Owner': 'Invented'})
        self.assertIsNone(self.state.completed_readback)
        self.assertNotIn('observed_edit', self.state.completed_check or {})

    def test_wrong_executed_arguments_do_not_trigger_a_readback(self):
        self.observe()
        name = 'table_update_cell_target'
        def native(args):
            result = json.loads(self.adapter.execute(name, args, **self.ctx))
            result['resolvedArguments']['updates'][0]['value'] = 'invented'
            return json.dumps(result)
        with patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('Unbound read')):
            result = json.loads(self.adapter.tool_execution(name, args={}, next_call=native, **self.ctx))
        self.assertNotIn('incise_edit_progress', result)
        self.assertNotIn('observed_edit', self.state.completed_check or {})

    def test_read_permission_revoked_after_check_prevents_row_readback(self):
        from importlib import import_module
        verification = import_module(self.plugin.__name__ + '.workflow_verification')
        self.observe()
        actual = verification.verify
        allowed = self.plugin.safety.check_read
        revoked = False
        def verify_then_revoke(*args):
            nonlocal revoked
            result = actual(*args)
            self.assertTrue(result['verified'])
            revoked = True
            return result
        def check_read(path):
            return 'Permission revoked' if revoked else allowed(path)
        with patch.object(verification, 'verify', side_effect=verify_then_revoke), \
                patch.object(self.plugin.safety, 'check_read', side_effect=check_read), \
                patch.object(self.plugin.safe_routed, '_run_read', side_effect=AssertionError('Denied read')):
            result = self.execute()
            self.assertNotIn('incise_edit_progress', result)
            self.assertNotIn('Check facts:', json.dumps(self.request()))

    def test_completed_check_is_not_presented_as_current_after_changed_or_denied_file(self):
        self.observe(); self.execute()
        original = self.path.read_bytes()
        self.path.write_bytes(original + b'Concurrent change\n')
        self.assertNotIn('Check facts:', json.dumps(self.request()))
        self.path.write_bytes(original)
        with patch.object(self.plugin.safety, 'check_read', return_value='Denied'):
            self.assertNotIn('Check facts:', json.dumps(self.request()))
        self.path.unlink()
        self.assertNotIn('Check facts:', json.dumps(self.request()))

    def test_unverified_wrong_path_or_hash_check_never_becomes_completion_context(self):
        from importlib import import_module
        workflow_verification = import_module(self.plugin.__name__ + '.workflow_verification')
        actual = workflow_verification.verify
        for fault in ['verified', 'path', 'hash']:
            self.path.write_bytes(self.body.encode()); self.prepare(); self.observe()
            def corrupt(*args):
                value = copy.deepcopy(actual(*args))
                if fault == 'verified': value['verified'] = False
                elif fault == 'path': value['report']['path'] = str(self.path.with_name('other.md'))
                else: value['report']['hash'] = '0' * 64
                return value
            with patch.object(workflow_verification, 'verify', side_effect=corrupt):
                self.execute()
            self.assertNotIn('Check facts:', json.dumps(self.request()))

    def test_completed_check_is_not_reused_across_turn_or_replaced_state(self):
        self.observe(); self.execute()
        old = self.state
        request = {'tools': [{'type': 'function', 'function': {'name': name, 'parameters': {}}}
                             for name in ['terminal', 'read_file', 'table_edit']], 'messages': []}
        other = self.adapter.llm_request(request=request, **{**self.ctx, 'model': 'another-model'})
        self.assertNotIn('Check facts:', json.dumps(other))
        self.prepare('Just inspect nothing.', turn_id='two')
        self.assertNotIn('Check facts:', json.dumps(self.request()))
        self.assertEqual(self.adapter._completed_check_context(old, 'observed', 'task', 'one'), '')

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

    def test_blocked_patch_requires_real_action_then_actual_completion_releases_choice(self):
        self.request(self.persisted_history())
        refused = self.adapter.pre_tool_call('patch', args={
            'path': str(self.path), 'old_string': 'atlas', 'new_string': 'wrong'}, **self.ctx)
        self.assertEqual(refused['action'], 'block')
        original = self.path.read_bytes()
        self.foreign(json.dumps({'error': refused['message']}), name='patch')
        with patch.object(self.adapter, '_pending_table_tool_choice', return_value=False):
            baseline = self.request()
        required = self.request()
        self.assertEqual(required['tool_choice'], 'required')
        self.assertEqual({k: v for k, v in required.items() if k != 'tool_choice'}, baseline)
        self.assertTrue({'terminal', 'read_file', 'table_update_cell_target'}.issubset(
            {t['function']['name'] for t in required['tools']}))
        self.assertEqual(self.path.read_bytes(), original)
        result = self.execute()
        self.assertTrue(result['verification']['verified'])
        replayed = self.adapter.llm_request(request=required, **self.ctx)['request']
        self.assertEqual(replayed['tool_choice'], 'auto')
        self.assertNotEqual(self.request().get('tool_choice'), 'required')

    def test_only_real_active_prepared_refusal_releases_action_requirement(self):
        self.observe(); self.assertEqual(self.request()['tool_choice'], 'required')
        self.foreign('{"error":"Unrelated failure"}')
        self.assertEqual(self.request()['tool_choice'], 'required')
        self.path.write_bytes(self.path.read_bytes() + b'Concurrent change\n')
        refused = self.execute()
        self.assertTrue(refused['stale'])
        self.assertNotEqual(self.request().get('tool_choice'), 'required')
        self.assertFalse(self.state.completed)
        self.path.write_bytes(self.body.encode()); self.prepare()
        self.request(self.persisted_history())
        self.foreign('{"error":"No matching routed request"}', name='table_update_cell_target')
        self.assertEqual(self.request()['tool_choice'], 'required',
                         'A call before binding was active is not a real prepared refusal')

    def test_pending_action_preserves_explicit_caller_choices(self):
        for choice in ['none', 'required', {'type': 'function', 'function': {'name': 'terminal'}}]:
            self.prepare(); self.observe()
            self.assertEqual(self.request(tool_choice=choice)['tool_choice'], choice)
        for choice in [None, 'auto']:
            self.prepare(); self.observe()
            self.assertEqual(self.request(tool_choice=choice)['tool_choice'], 'required')

    def test_action_requirement_cannot_borrow_other_models_policies_or_turns(self):
        for prompt, extra in [(self.prompt, {'model': 'another-model'}),
                              ('Do not edit any files. ' + self.prompt, {}),
                              (self.prompt + ' Also run pwd.', {})]:
            self.prepare(prompt, **extra)
            self.assertNotEqual(self.request().get('tool_choice'), 'required')
        self.prepare(); self.observe()
        request = {'messages': [{'role': 'system', 'content': 'Operator'}], 'tools': [
            {'type': 'function', 'function': {'name': n, 'parameters': {}}}
            for n in ['terminal', 'read_file', 'table_edit', 'md_tables']]}
        for extra in [{'turn_id': 'stale'}, {'session_id': 'other'}]:
            result = self.adapter.llm_request(request=copy.deepcopy(request), **{**self.ctx, **extra})
            self.assertNotEqual(result['request'].get('tool_choice'), 'required')


if __name__ == '__main__':
    unittest.main()
