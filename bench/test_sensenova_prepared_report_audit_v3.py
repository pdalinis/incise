"""Synthetic audit controls; never native execution or model qualification."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_prepared_report_audit_v3 import OPERATIONS, audit, audit_row, expected_report


class PreparedAuditV3Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='incise-prepared-audit65-')
        self.addCleanup(temporary.cleanup)
        self.pool = Path(temporary.name).resolve()

    def fixture(self, tool='table_add_row_target', ordered=False):
        route, operation = OPERATIONS[tool]
        doc = '# Root\n\n## Components\n\nNew content.\n\n## Other\n\nRetained.\n'
        digest = hashlib.sha256(doc.encode()).hexdigest()
        path = str(self.pool / 'work/project/doc.md')
        findings = [dict(code='table.ragged_alignment', severity='info', repair_class='explicit',
                         address={'table': {'heading': 'Root > ' + heading, 'ordinal': 0}})
                    for heading in ['Components', 'Other']]
        check = {'path': path, 'hash': digest, 'status': 'info', 'findings': findings}
        inputs = ({'table': {'heading': 'Root > Components', 'ordinal': 0},
                   'values': ['new', 'ready', 'Riley'] if ordered else
                             {'Component': 'new', 'Status': 'ready', 'Owner': 'Riley'}}
                  if tool == 'table_add_row_target' else {'section': 'Root > Old', 'text': 'New content.'})
        native = {'route': route, 'exitCode': 0, 'changed': True, 'validated': True,
                  'resolvedArguments': inputs, 'path': path, 'hash': digest,
                  'verification': {'source': 'incise-check', 'verified': True,
                                   'exitCode': 0, 'report': copy.deepcopy(check)}}
        row = {'stage': 'live', 'case_id': 'prepared', 'turn': 1, 'work': str(self.pool / 'work'),
               'documents': {'doc.md': doc}, 'final_tree': {'doc.md': digest},
               'checks': {'doc.md': copy.deepcopy(check)},
               'tool_results': [{'name': tool, 'is_error': False, 'details': native}]}
        report = {'status': 'applied', 'file': path, 'operation': operation,
                  'resolved_input': copy.deepcopy(inputs), 'structural_check': {
                      'status': 'info', 'finding_count': 2, 'findings': [{
                          'code': 'table.ragged_alignment', 'severity': 'info',
                          'repair_class': 'explicit', 'count': 2}]}}
        self.assertEqual(expected_report(row, tool, native), report)
        text = json.dumps(report, ensure_ascii=True, separators=(',', ':'))
        first = [{'role': 'user', 'content': 'Apply the requested change.'}]
        executed = [{'role': 'assistant', 'tool_calls': [{'id': 'current', 'function': {
            'name': tool, 'arguments': '{}'}}]}, {'role': 'tool', 'tool_call_id': 'current',
                                                'content': json.dumps(native)}]
        row['provider_requests'] = [{'payload': {'messages': first}}, {
            'payload': {'messages': first + executed, 'grammar': 'root ::= ' + json.dumps(text) + '\n',
                        'tool_choice': 'none', 'grammar_lazy': False,
                        'chat_template_kwargs': {'enable_thinking': False}, 'tools': [
                            {'function': {'name': name}} for name in ['read_file', 'terminal', tool]]},
            'forwarded_to_model': True, 'response': {'status': 200, 'content_type': 'application/json',
                'body': json.dumps({'choices': [{'index': 0, 'message': {
                    'role': 'assistant', 'content': text}, 'finish_reason': 'stop'}]})}}]
        row['final_content'] = text
        return row

    def test_section_contract_retained_and_named_and_ordered_table_inputs_supported(self):
        for tool in OPERATIONS:
            with self.subTest(tool=tool):
                row = self.fixture(tool)
                self.assertTrue(audit_row(row, True)['actual_generated_exact'])
        row = self.fixture(ordered=True)
        result = audit_row(row, True)
        self.assertEqual(result['report']['resolved_input']['values'], ['new', 'ready', 'Riley'])
        self.assertEqual(result['report']['structural_check']['finding_count'], 2)

    def test_checker_locations_must_match_independent_file_check(self):
        row = self.fixture()
        value = row['tool_results'][0]['details']
        value['verification']['report']['findings'][1]['address']['table']['heading'] = 'Root > Components'
        # Native and retained wire data now agree, while the separate checker
        # still records one finding in each table. Grouped report counts match.
        row['provider_requests'][-1]['payload']['messages'][-1]['content'] = json.dumps(value)
        with self.assertRaises(AssertionError):
            audit_row(row, True)

    def test_native_input_types_execution_and_final_file_hash_are_checked(self):
        for fault in ['bool-exit', 'bad-route', 'unchanged', 'unvalidated', 'bool-ordinal',
                      'extra-address', 'bool-cell', 'empty-values', 'stale-hash', 'wrong-document',
                      'wrong-check', 'missing-check', 'wrong-stage', 'bool-check-exit']:
            with self.subTest(fault=fault):
                row = self.fixture()
                native = row['tool_results'][0]['details']
                if fault == 'bool-exit': native['exitCode'] = True
                elif fault == 'bad-route': native['route'] = 'other'
                elif fault == 'unchanged': native['changed'] = False
                elif fault == 'unvalidated': native['validated'] = False
                elif fault == 'bool-ordinal': native['resolvedArguments']['table']['ordinal'] = True
                elif fault == 'extra-address': native['resolvedArguments']['table']['unexpected'] = 1
                elif fault == 'bool-cell': native['resolvedArguments']['values']['Owner'] = True
                elif fault == 'empty-values': native['resolvedArguments']['values'] = []
                elif fault == 'stale-hash': row['final_tree']['doc.md'] = '0' * 64
                elif fault == 'wrong-document': row['documents']['doc.md'] += 'Extra'
                elif fault == 'wrong-check': row['checks']['doc.md']['status'] = 'clean'
                elif fault == 'missing-check': row.pop('checks')
                elif fault == 'wrong-stage': row['stage'] = 'cpu'
                else: native['verification']['exitCode'] = True
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    audit_row(row, True)

    def test_literal_wire_generation_and_current_tool_binding_faults_are_rejected(self):
        for fault in ['wrong-input', 'wrong-operation', 'overclaim', 'wrong-count', 'wrong-status',
                      'no-grammar', 'lazy', 'auto-tools', 'hidden-tools', 'no-tool-message',
                      'old-tool-message', 'wrong-call', 'duplicate-result', 'extra-content',
                      'extra-reasoning', 'generated-tool', 'not-forwarded', 'wrong-final', 'http-failure']:
            with self.subTest(fault=fault):
                row = self.fixture()
                q = row['provider_requests'][-1]
                payload = q['payload']
                if fault in ['wrong-input', 'wrong-operation', 'overclaim', 'wrong-count', 'wrong-status']:
                    report = json.loads(row['final_content'])
                    if fault == 'wrong-input': report['resolved_input']['values']['Owner'] = 'Invented'
                    elif fault == 'wrong-operation': report['operation'] = 'section-append'
                    elif fault == 'overclaim': report['checker_proves_row_correctness'] = True
                    elif fault == 'wrong-count': report['structural_check']['finding_count'] = 1
                    else: report['structural_check']['status'] = 'clean'
                    payload['grammar'] = 'root ::= ' + json.dumps(json.dumps(report)) + '\n'
                elif fault == 'no-grammar': payload.pop('grammar')
                elif fault == 'lazy': payload['grammar_lazy'] = True
                elif fault == 'auto-tools': payload['tool_choice'] = 'auto'
                elif fault == 'hidden-tools': payload['tools'] = []
                elif fault == 'no-tool-message': payload['messages'] = payload['messages'][:1]
                elif fault == 'old-tool-message': row['provider_requests'][0]['payload']['messages'] = copy.deepcopy(payload['messages'])
                elif fault == 'wrong-call': payload['messages'][1]['tool_calls'][0]['function']['name'] = 'other'
                elif fault == 'duplicate-result': payload['messages'].append(copy.deepcopy(payload['messages'][-1]))
                elif fault == 'not-forwarded': q['forwarded_to_model'] = False
                elif fault == 'wrong-final': row['final_content'] += ' Extra'
                elif fault == 'http-failure': q['response']['status'] = 500
                else:
                    response = json.loads(q['response']['body'])
                    message = response['choices'][0]['message']
                    if fault == 'extra-content': message['content'] += ' Checker proves the row.'
                    elif fault == 'extra-reasoning': message['reasoning_content'] = 'Unsupported claim'
                    else: message['tool_calls'] = [{'function': {'name': 'other'}}]
                    q['response']['body'] = json.dumps(response)
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    audit_row(row, True)

    def test_all_native_repeat_probe_constraints_checked_but_actual_exactly_one(self):
        row = self.fixture()
        row['stage'] = 'cpu'
        row['provider_requests'].append(copy.deepcopy(row['provider_requests'][-1]))
        for q in row['provider_requests'][1:]:
            q['forwarded_to_model'] = False
            q['response']['body'] = json.dumps({'choices': [{'message': {'content': 'scripted'},
                                                           'finish_reason': 'stop'}]})
        result = audit_row(row, False)
        self.assertEqual(result['constrained_requests'], 2)
        self.assertFalse(result['actual_generated_exact'])
        row['provider_requests'][-1]['payload']['tool_choice'] = 'auto'
        with self.assertRaises(AssertionError):
            audit_row(row, False)
        row = self.fixture()
        row['provider_requests'].append(copy.deepcopy(row['provider_requests'][-1]))
        with self.assertRaises(AssertionError):
            audit_row(row, True)

    def test_complete_pool_order_count_stage_and_stopped_status(self):
        first, second = self.fixture(), self.fixture()
        first['case_id'], second['case_id'] = 'one', 'two'
        plan = {'cases': [{'id': 'one', 'turns': [{}]}, {'id': 'two', 'turns': [{}]}]}
        (self.pool / 'plan.json').write_text(json.dumps(plan))
        for name, rows, stage, stopped, count, passing in [
                ('complete', [first, second], 'live', None, 2, True),
                ('reordered', [second, first], 'live', None, 2, False),
                ('duplicate', [first, first], 'live', None, 2, False),
                ('missing', [first], 'live', None, 1, False),
                ('count', [first, second], 'live', None, 1, False),
                ('stage', [first, second], 'cpu', None, 2, False),
                ('stopped', [first, second], 'live', 'hold', 2, False)]:
            with self.subTest(name=name):
                (self.pool / 'raw.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
                (self.pool / 'summary.json').write_text(json.dumps(
                    {'stage': stage, 'stopped': stopped, 'recorded_turns': count}))
                self.assertEqual(audit(self.pool, True)['errors'] == [], passing)

    def test_actual_unconstrained_old64_table_add_does_not_supply_new_contract(self):
        raw = Path(__file__).resolve().parent / 'results' / (
            'sensenova_hermes_candidate010_verified_cap_primary56_s307_v64_v1_20261203_live/raw.jsonl')
        rows = [json.loads(line) for line in raw.read_text().splitlines()]
        self.assertEqual(len(rows), 3)
        for row in rows:
            with self.subTest(case=row['case_id']):
                with self.assertRaisesRegex(AssertionError, 'Require a prepared report request'):
                    audit_row(row, True)


if __name__ == '__main__':
    unittest.main()
