"""Synthetic audit rejection tests; these are not model qualification evidence."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_section_report_audit_v2 import OPERATIONS, audit, audit_row, expected_report


class SectionAuditV2Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='incise-section-audit-')
        self.addCleanup(temporary.cleanup)
        self.pool = Path(temporary.name)

    def fixture(self, tool):
        route, _ = OPERATIONS[tool]
        doc = '# Root\n\n## Setup\n\nNew introduction.\n'
        digest = hashlib.sha256(doc.encode()).hexdigest()
        path = str(self.pool / 'work/project/doc.md')
        native = {'route': route, 'exitCode': 0, 'changed': True, 'validated': True,
            'resolvedArguments': {'section': 'Root > Install', 'text': 'New introduction.'},
            'path': path, 'hash': digest, 'verification': {'source': 'incise-check',
                'verified': True, 'exitCode': 0, 'report': {'path': path, 'hash': digest,
                    'status': 'clean', 'findings': []}}}
        row = {'case_id': 'section', 'turn': 1, 'work': str(self.pool / 'work'),
            'documents': {'doc.md': doc}, 'final_tree': {'doc.md': digest},
            'tool_results': [{'name': tool, 'is_error': False, 'details': native}]}
        report = expected_report(row, tool, native)
        text = json.dumps(report, ensure_ascii=True, separators=(',', ':'))
        messages = [{'role': 'user', 'content': 'Apply the requested change.'}]
        executed = [{'role': 'assistant', 'tool_calls': [{'id': 'current', 'function': {
            'name': tool, 'arguments': '{}'}}]}, {'role': 'tool', 'tool_call_id': 'current',
            'content': json.dumps(native)}]
        row['provider_requests'] = [{'payload': {'messages': messages}}, {
            'payload': {'messages': messages + executed, 'grammar': 'root ::= ' + json.dumps(text) + '\n',
                'tool_choice': 'none', 'grammar_lazy': False,
                'chat_template_kwargs': {'enable_thinking': False}, 'tools': [
                    {'function': {'name': name}} for name in ['read_file', 'terminal', tool]]},
            'forwarded_to_model': True, 'response': {'content_type': 'application/json',
                'body': json.dumps({'choices': [{'index': 0, 'message': {'role': 'assistant',
                    'content': text}, 'finish_reason': 'stop'}]})}}]
        row['final_content'] = text
        return row

    def test_all_declared_section_operations_and_native_vs_actual_distinction(self):
        for tool in OPERATIONS:
            with self.subTest(tool=tool):
                row = self.fixture(tool)
                self.assertTrue(audit_row(row, True)['actual_generated_exact'])
                q = row['provider_requests'][-1]
                q['response']['body'] = json.dumps({'choices': [{'message': {'content': 'scripted'},
                                                                'finish_reason': 'stop'}]})
                q['forwarded_to_model'] = False
                self.assertFalse(audit_row(row, False)['actual_generated_exact'])
                with self.assertRaises(AssertionError):
                    audit_row(row, True)

    def test_report_execution_hash_wire_and_generation_faults_are_rejected(self):
        baseline = self.fixture('section_replace_target')
        for fault in ['wrong-input', 'wrong-operation', 'overclaim', 'wrong-count', 'wrong-status',
                      'stale-hash', 'wrong-document', 'bad-route', 'unexecuted', 'no-grammar',
                      'lazy', 'auto-tools', 'hidden-tools', 'no-tool-message', 'old-tool-message',
                      'wrong-call', 'duplicate-result', 'extra-content', 'extra-reasoning',
                      'generated-tool', 'not-forwarded', 'wrong-final']:
            with self.subTest(fault=fault):
                row = copy.deepcopy(baseline)
                q = row['provider_requests'][-1]
                p = q['payload']
                if fault in ['wrong-input', 'wrong-operation', 'overclaim', 'wrong-count', 'wrong-status']:
                    report = json.loads(row['final_content'])
                    if fault == 'wrong-input': report['resolved_input']['text'] = 'Invented'
                    elif fault == 'wrong-operation': report['operation'] = 'section-append'
                    elif fault == 'overclaim': report['checker_proves_correctness'] = True
                    elif fault == 'wrong-count': report['structural_check']['finding_count'] = 2
                    else: report['structural_check']['status'] = 'info'
                    p['grammar'] = 'root ::= ' + json.dumps(json.dumps(report)) + '\n'
                elif fault == 'stale-hash': row['final_tree']['doc.md'] = '0' * 64
                elif fault == 'wrong-document': row['documents']['doc.md'] += 'Extra'
                elif fault == 'bad-route': row['tool_results'][0]['details']['route'] = 'another'
                elif fault == 'unexecuted': row['tool_results'] = []
                elif fault == 'no-grammar': p.pop('grammar')
                elif fault == 'lazy': p['grammar_lazy'] = True
                elif fault == 'auto-tools': p['tool_choice'] = 'auto'
                elif fault == 'hidden-tools': p['tools'] = []
                elif fault == 'no-tool-message': p['messages'] = p['messages'][:1]
                elif fault == 'old-tool-message': row['provider_requests'][0]['payload']['messages'] = copy.deepcopy(p['messages'])
                elif fault == 'wrong-call': p['messages'][1]['tool_calls'][0]['function']['name'] = 'other'
                elif fault == 'duplicate-result': p['messages'].append(copy.deepcopy(p['messages'][-1]))
                elif fault == 'not-forwarded': q['forwarded_to_model'] = False
                elif fault == 'wrong-final': row['final_content'] += ' Extra'
                else:
                    response = json.loads(q['response']['body'])
                    message = response['choices'][0]['message']
                    if fault == 'extra-content': message['content'] += ' Checker proves correctness.'
                    elif fault == 'extra-reasoning': message['reasoning_content'] = 'Unsupported assertion'
                    else: message['tool_calls'] = [{'function': {'name': 'other'}}]
                    q['response']['body'] = json.dumps(response)
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    audit_row(row, True)

    def test_info_grouping_and_pool_population_are_checked(self):
        row = self.fixture('section_replace_target')
        native = row['tool_results'][0]['details']
        report = native['verification']['report']
        report['status'] = 'info'
        report['findings'] = [{'code': 'table.ragged_alignment', 'severity': 'info',
                               'repair_class': 'explicit'}] * 2
        expected = expected_report(row, 'section_replace_target', native)
        self.assertEqual(expected['structural_check']['findings'][0]['count'], 2)
        report['status'] = 'clean'
        with self.assertRaises(AssertionError):
            expected_report(row, 'section_replace_target', native)
        row = self.fixture('section_replace_target')
        (self.pool / 'plan.json').write_text(json.dumps({'cases': [{'id': 'section', 'turns': [{}]}]}))
        (self.pool / 'summary.json').write_text(json.dumps({'stage': 'live', 'stopped': None}))
        for population, passing in [([row], True), ([], False), ([row, row], False)]:
            (self.pool / 'raw.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in population))
            self.assertEqual(audit(self.pool, True)['errors'] == [], passing)

    def test_scripted_repeat_probe_and_final_both_require_exact_native_report(self):
        row = self.fixture('section_replace_target')
        row['provider_requests'].append(copy.deepcopy(row['provider_requests'][-1]))
        for q in row['provider_requests'][1:]:
            q['forwarded_to_model'] = False
        result = audit_row(row, False)
        self.assertEqual(result['constrained_requests'], 2)
        self.assertFalse(result['actual_generated_exact'])
        with self.assertRaises(AssertionError):
            audit_row(row, True)
        row['provider_requests'][-1]['payload']['tool_choice'] = 'auto'
        with self.assertRaises(AssertionError):
            audit_row(row, False)
