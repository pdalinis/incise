"""Synthetic record-shape tests; no native or model qualification claim."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_verified_promotion_audit_v1 import audit, expected_report


class PromotionAuditTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='incise-promotion-audit-')
        self.addCleanup(temporary.cleanup)
        self.pool = Path(temporary.name)
        document = '# Root\n\n## API\n'
        digest = hashlib.sha256(document.encode()).hexdigest()
        file = str(self.pool/'work/project/doc.md')
        self.native = {'exitCode': 0, 'changed': True, 'validated': True,
            'route': 'section-set-level-target', 'resolvedArguments': {'section': 'Root > Reference > API', 'level': 2, 'subtree': True},
            'path': file, 'hash': digest, 'verification': {'source': 'incise-check', 'verified': True, 'exitCode': 0,
                'report': {'path': file, 'hash': digest, 'status': 'clean', 'findings': []}}}
        self.row = {'case_id': 'promotion', 'turn': 1, 'work': str(self.pool/'work'),
            'documents': {'doc.md': document}, 'final_tree': {'doc.md': digest},
            'tool_results': [{'name': 'section_set_level_target', 'is_error': False, 'details': self.native}],
            'provider_requests': []}
        self.report = expected_report(self.row, self.native)
        self.text = json.dumps(self.report, ensure_ascii=True, separators=(',', ':'))
        self.request = {'payload': {'grammar': 'root ::= '+json.dumps(self.text)+'\n', 'tool_choice': 'none',
            'grammar_lazy': False, 'chat_template_kwargs': {'enable_thinking': False},
            'tools': [{'function': {'name': name}} for name in ['read_file', 'terminal', 'section_set_level_target']]},
            'forwarded_to_model': True, 'response': {'content_type': 'application/json',
                'body': json.dumps({'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': self.text}, 'finish_reason': 'stop'}]})}}
        self.row['provider_requests'] = [self.request]
        self.row['final_content'] = self.text
        (self.pool/'plan.json').write_text(json.dumps({'cases': [{'id': 'promotion', 'turns': [
            {'operations': [{'op': 'section-set-level'}]}]}]}))

    def run_audit(self, actual=True):
        (self.pool/'raw.jsonl').write_text(json.dumps(self.row)+'\n')
        (self.pool/'summary.json').write_text(json.dumps({'stage': 'live' if actual else 'cpu', 'stopped': None}))
        return audit(self.pool, actual)

    def test_exact_actual_report_and_native_wire_have_distinct_claims(self):
        actual = self.run_audit()
        self.assertEqual(actual['errors'], [])
        self.assertTrue(actual['evidence'][0]['actual_generated_exact'])
        self.request['response']['body'] = json.dumps({'choices': [{'message': {'content': 'Scripted diagnostic'}, 'finish_reason': 'stop'}]})
        native = self.run_audit(False)
        self.assertEqual(native['errors'], [])
        self.assertFalse(native['evidence'][0]['actual_generated_exact'])
        self.assertTrue(self.run_audit()['errors'])

    def test_false_report_fields_extra_text_and_wrong_current_hash_are_rejected(self):
        baseline = copy.deepcopy(self.row)
        for fault in ['fake-name', 'wrong-level', 'wrong-count', 'wrong-status', 'stale-hash', 'unexecuted',
                      'no-grammar', 'tool-choice', 'lazy', 'extra-output', 'generated-tool', 'not-actual']:
            with self.subTest(fault=fault):
                self.row = copy.deepcopy(baseline)
                request = self.row['provider_requests'][0]
                if fault in ['fake-name', 'wrong-level', 'wrong-count', 'wrong-status']:
                    report = copy.deepcopy(self.report)
                    if fault == 'fake-name': report['descendants'] = ['Prelude', 'Coda']
                    elif fault == 'wrong-level': report['resolved_input']['level'] = 3
                    elif fault == 'wrong-count': report['structural_check']['finding_count'] = 6
                    else: report['structural_check']['status'] = 'warning'
                    request['payload']['grammar'] = 'root ::= '+json.dumps(json.dumps(report))+'\n'
                elif fault == 'stale-hash': self.row['final_tree']['doc.md'] = '0'*64
                elif fault == 'unexecuted': self.row['tool_results'] = []
                elif fault == 'no-grammar': request['payload'].pop('grammar')
                elif fault == 'tool-choice': request['payload']['tool_choice'] = 'auto'
                elif fault == 'lazy': request['payload']['grammar_lazy'] = True
                elif fault == 'not-actual': request['forwarded_to_model'] = False
                else:
                    response = json.loads(request['response']['body'])
                    message = response['choices'][0]['message']
                    if fault == 'extra-output': message['content'] += ' Also promoted Coda.'
                    else: message['tool_calls'] = [{'function': {'name': 'other'}}]
                    request['response']['body'] = json.dumps(response)
                self.assertTrue(self.run_audit()['errors'])
