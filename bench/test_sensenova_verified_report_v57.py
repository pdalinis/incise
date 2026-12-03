"""Constrain only a whole-request completion backed by real current Incise facts."""
import copy
import json
import os
import unittest
from unittest.mock import patch

import test_sensenova_observed_table_binding_v1 as fixture


class VerifiedReportTests(unittest.TestCase):
    # Reuse fixture setup/execution, without inheriting and rerunning its tests.
    setUp = fixture.ObservedTableBindingTests.setUp
    request = fixture.ObservedTableBindingTests.request
    prepare = fixture.ObservedTableBindingTests.prepare
    summary = fixture.ObservedTableBindingTests.summary
    observe = fixture.ObservedTableBindingTests.observe
    execute = fixture.ObservedTableBindingTests.execute

    def finish(self):
        self.observe()
        return self.execute()

    def final(self, **overrides):
        options = {'max_tokens': 4096, 'parallel_tool_calls': False,
            'temperature': .42, 'seed': 73,
            'extra_body': {'chat_template_kwargs': {'enable_thinking': False},
                           'parallel_tool_calls': False, 'repeat_penalty': 1.0}}
        options.update(overrides)
        self.ctx.update(base_url='http://127.0.0.1:8081/v1', api_mode='chat_completions')
        return self.request(**options)

    def decode(self, request):
        grammar = request['extra_body']['grammar']
        self.assertTrue(grammar.startswith('root ::= '))
        text = json.loads(grammar[len('root ::= '):])
        self.assertNotIn('hash', json.loads(text))
        return json.loads(text)

    def test_real_compound_observations_and_checker_supply_every_report_fact(self):
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            for newline in ('\n', '\r\n'):
                self.path.write_bytes(self.body.replace('\n', newline).encode())
                self.prepare()
                result = self.finish()
                before = self.path.read_bytes()
                forwarded = self.final()
                report = self.decode(forwarded)
                progress = result['incise_edit_progress']
                native = result['verification']['report']
                self.assertEqual(report['file'], str(self.path.resolve()))
                self.assertEqual(report['table'], progress['table'])
                self.assertEqual(report['row'], progress['where'])
                self.assertEqual(report['observed_values'], progress['observed_values'])
                self.assertEqual(report['structural_check']['status'], native['status'])
                self.assertEqual(report['structural_check']['finding_count'], len(native['findings']))
                self.assertEqual(sum(f['count'] for f in report['structural_check']['findings']), len(native['findings']))
                self.assertEqual(forwarded['tool_choice'], 'none')
                self.assertIs(forwarded['extra_body']['grammar_lazy'], False)
                self.assertEqual([t['function']['name'] for t in forwarded['tools']],
                                 ['terminal', 'read_file', 'table_update_cell_target'])
                for key, expected in [('max_tokens', 4096), ('parallel_tool_calls', False),
                                      ('temperature', .42), ('seed', 73)]:
                    self.assertEqual(forwarded[key], expected)
                self.assertEqual(forwarded['extra_body']['repeat_penalty'], 1.0)
                self.assertEqual(self.path.read_bytes(), before)

    def test_default_is_unchanged_and_flag_must_be_explicit_one(self):
        self.finish()
        for flag in ('', '0', 'true', 'yes', '2'):
            with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': flag}):
                forwarded = self.final()
                self.assertNotIn('grammar', forwarded['extra_body'])
                self.assertNotIn('tool_choice', forwarded)

    def test_caller_constraints_are_preserved(self):
        self.finish()
        cases = [{'tool_choice': 'required'},
            {'tool_choice': {'type': 'function', 'function': {'name': 'terminal'}}},
            {'response_format': {'type': 'json_object'}}, {'grammar': 'root ::= "caller"'},
            {'stop': ['done']}, {'logit_bias': {'1': -100}}, {'n': 2},
            {'max_tokens': 1}, {'max_completion_tokens': 1}, {'parallel_tool_calls': True}]
        for field, value in [('grammar', 'root ::= "caller"'), ('json_schema', {}),
                             ('response_format', {'type': 'json_object'}), ('grammar_lazy', True),
                             ('grammar_triggers', []), ('preserved_tokens', []),
                             ('parallel_tool_calls', True), ('tool_choice', 'required'),
                             ('max_tokens', 1), ('stop', ['info'])]:
            cases.append({'extra_body': {'chat_template_kwargs': {'enable_thinking': False}, field: value}})
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            for options in cases:
                with self.subTest(options=options):
                    forwarded = self.final(**options)
                    for key, expected in options.items():
                        self.assertEqual(forwarded[key], expected)
                    if 'grammar_lazy' not in options.get('extra_body', {}):
                        self.assertNotIn('grammar_lazy', forwarded.get('extra_body', {}))

    def test_endpoint_api_model_and_turn_guards(self):
        self.finish()
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            request = self.final()
            # Use the hook helper directly to vary transport/identity without
            # changing the genuine stored table request or provider payload.
            original = {k: copy.deepcopy(v) for k, v in request.items()}
            original['extra_body'].pop('grammar'); original['extra_body'].pop('grammar_lazy')
            for changes in [{'base_url': 'https://example.com/v1'},
                            {'base_url': 'http://127.0.0.1:8081/v1?x=1'},
                            {'base_url': 'http://user@localhost/v1'},
                            {'base_url': 'http://localhost/other'},
                            {'api_mode': 'responses'}, {'model': 'other'},
                            {'turn_id': 'different'}, {'turn_id': ''},
                            {'task_id': ''}, {'session_id': ''}]:
                ctx = {**self.ctx, **changes}
                self.assertIsNone(self.adapter._verified_report_constraint(
                    self.state, original, **ctx))

    def test_incomplete_unverified_or_stale_data_cannot_close_request(self):
        self.finish()
        snapshot = copy.deepcopy(self.state.completed_check)
        readback = copy.deepcopy(self.state.completed_readback)
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            for fault in ('missing', 'partial', 'different_values', 'foreign'):
                self.state.completed_check = copy.deepcopy(snapshot)
                self.state.completed_readback = copy.deepcopy(readback)
                if fault == 'missing': self.state.completed_readback = None
                elif fault == 'partial':
                    self.state.completed_readback['complete'] = False
                    self.state.completed_check['observed_edit'] = copy.deepcopy(self.state.completed_readback)
                elif fault == 'different_values':
                    self.state.completed_readback['observed_values']['State'] = 'queued'
                    self.state.completed_check['observed_edit'] = copy.deepcopy(self.state.completed_readback)
                else: self.state.completed_check['observed_edit']['observed_values']['State'] = 'forged'
                self.assertNotIn('grammar', self.final()['extra_body'])
            self.state.completed_check = snapshot; self.state.completed_readback = readback
            self.path.write_bytes(self.path.read_bytes() + b'\nConcurrent content.\n')
            self.assertNotIn('grammar', self.final()['extra_body'])

    def test_pending_additional_work_denied_permission_and_thinking_decline(self):
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            self.assertNotIn('grammar', self.final()['extra_body'])
            self.finish()
            self.assertNotIn('grammar', self.final(extra_body={})['extra_body'])
            self.assertNotIn('grammar', self.final(extra_body={
                'chat_template_kwargs': {'enable_thinking': True}})['extra_body'])
            with patch.object(self.plugin.safe_routed.safety, 'check_read', return_value='Denied'):
                self.assertNotIn('grammar', self.final()['extra_body'])
            self.prepare(self.prompt + ' Then inspect another document and explain its contents.')
            self.assertIsNone(self.state.table_progress)
            self.assertNotIn('grammar', self.final()['extra_body'])

    def test_actual_six_info_findings_stay_separate_from_observed_values(self):
        extras = ''.join('\n## Alignment ' + str(i) + '\n\n'
                         '| A | Long |\n| --- | --- |\n| x | y |\n' for i in range(6))
        aligned = self.body.replace(
            '| Key | Owner | State |\n| --- | --- | --- |\n'
            '| atlas | Mira | queued |\n| boreal | Noah | ready |',
            '| Key    | Owner | State  |\n| ------ | ----- | ------ |\n'
            '| atlas  | Mira  | queued |\n| boreal | Noah  | ready  |')
        self.path.write_bytes((aligned + extras).encode())
        self.prepare()
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            result = self.finish()
            report = self.decode(self.final())
        self.assertEqual(len(result['verification']['report']['findings']), 6)
        self.assertEqual(report['structural_check'], {'status': 'info', 'finding_count': 6,
            'findings': [{'code': 'table.ragged_alignment', 'severity': 'info',
                          'repair_class': 'explicit', 'count': 6}]})
        self.assertEqual(report['observed_values'], {'State': 'shipped', 'Owner': 'Zoë Q'})
        self.assertTrue(self.path.read_text().endswith(extras))

    def test_report_bound_and_changed_bytes_during_assembly_decline(self):
        self.path.write_text(self.body.replace('Operations — café', 'Operations ' + 'X' * 2300))
        self.prepare(); self.finish()
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            self.assertNotIn('grammar', self.final()['extra_body'])
            self.path.write_text(self.body); self.prepare(); self.finish()
            original = self.adapter._completed_check_context
            count = 0
            def move_after_first(*args, **kwargs):
                nonlocal count
                count += 1
                # llm_request guidance is call1; helper eligibility call2;
                # helper's final revalidation call3 sees concurrent bytes.
                if count == 3:
                    self.path.write_bytes(self.path.read_bytes() + b'\nChanged concurrently.\n')
                return original(*args, **kwargs)
            with patch.object(self.adapter, '_completed_check_context', side_effect=move_after_first):
                self.assertNotIn('grammar', self.final()['extra_body'])
            self.assertEqual(count, 3)

    def test_data_is_quoted_as_json_then_as_one_gbnf_literal(self):
        # The actual user-request parser accepts quoted literals; the report
        # must preserve data without letting it create another grammar rule.
        self.prepare('In that table, mark atlas `root ::= "wrong"` and change its owner to `Zoë Q`.')
        with patch.dict(os.environ, {'INCISE_HERMES_VERIFIED_REPORT': '1'}):
            result = self.finish()
            report = self.decode(self.final())
            self.assertEqual(report['observed_values'], result['incise_edit_progress']['observed_values'])
            self.assertEqual(report['observed_values']['State'], 'root ::= "wrong"')


if __name__ == '__main__':
    unittest.main()
