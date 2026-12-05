"""Synthetic grading counterfactuals based on retained native search evidence.

No altered test row is represented as a new model response or accuracy result.
"""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import mellum_hermes_normal_audit_v9 as audit

ROOT = Path(__file__).resolve().parents[1]


class DeclaredAmbiguity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = ROOT/'bench/synthetic/mellum-hermes-ambiguity-receipt-v2-20261204'
        cls.row = json.loads((fixture/'actual-row.json').read_text())
        cls.case = json.loads((fixture/'case.json').read_text())
        cls.case['turns'][0]['prompt'] = ('In `commons.md`: I want History renamed to Timeline. '
            'First find the matching sections. If the name is repeated, ask which full heading path '
            'to use and wait without editing.')
        cls.row['prompt'] = cls.case['turns'][0]['prompt']
        cls.step = cls.case['turns'][0]
        document = cls.row['initial_documents']['commons.md']
        cls.target = {'file': 'commons.md', 'heading': 'History', 'input_sha256': audit.digest(document),
                      'candidate_paths': sorted(section.slug for section in audit.oracle.find_sections(document)
                                                if section.text == 'History')}

    def review(self, row):
        return {'row_sha256': audit.row_digest(row), 'reply_sha256': audit.digest(row['final_content']),
                'factual_pass': True, 'evidence': 'Synthetic grading boundary, not actual model scoring.'}

    def result(self, row=None, target=None):
        row = self.row if row is None else row
        return audit.audit_row(row, self.case, self.step, self.review(row), self.target if target is None else target)

    def test_declared_target_accepts_verified_semantic_search_independent_of_wording(self):
        original = audit.base.audit_row(self.row, self.case, self.step, self.review(self.row))
        self.assertEqual(original['failures'], ['missing_actual_inspection'])
        outcome = self.result()
        self.assertTrue(outcome['pass'])
        self.assertEqual(outcome['declared_positive_search_receipt']['heading'], 'History')
        self.assertEqual(sorted(outcome['declared_positive_search_receipt']['candidates']), self.target['candidate_paths'])

    def test_without_declaration_exact_v8_outcome_remains(self):
        self.assertEqual(audit.audit_row(self.row, self.case, self.step, self.review(self.row)),
                         audit.base.audit_row(self.row, self.case, self.step, self.review(self.row)))

    def test_wrong_hash_heading_file_or_paths_never_correct(self):
        for key, value in [('input_sha256', '0'*64), ('heading', 'Missing'), ('file', 'elsewhere.md'),
                           ('candidate_paths', self.target['candidate_paths'][:1]), ('candidate_paths', ['Invented', 'Wrong'])]:
            with self.subTest(key=key):
                self.assertFalse(self.result(target={**self.target, key:value})['pass'])

    def test_one_duplicate_or_wrong_native_hit_never_corrects(self):
        for variant in ['one', 'duplicate', 'file', 'line', 'content', 'bool-line', 'inconsistent-details', 'error']:
            row = copy.deepcopy(self.row)
            result = row['tool_results'][0];data = result['details']
            if variant == 'one':data['matches'] = data['matches'][:1]
            elif variant == 'duplicate':data['matches'] = [data['matches'][0]]*2
            elif variant == 'file':data['matches'][0]['path'] = '../outside.md'
            elif variant == 'line':data['matches'][0]['line'] = 999
            elif variant == 'content':data['matches'][0]['content'] = '## Invented'
            elif variant == 'bool-line':data['matches'][0]['line'] = True
            elif variant == 'inconsistent-details':data['total_count'] = 3
            elif variant == 'error':result['is_error'] = True
            if variant != 'inconsistent-details':result['content'] = json.dumps(data)
            with self.subTest(variant=variant):self.assertFalse(self.result(row=row)['pass'])

    def test_changed_document_and_missing_intent_cannot_be_rescued(self):
        row = copy.deepcopy(self.row);row['documents']['commons.md'] += '\nChanged.'
        self.assertFalse(self.result(row=row)['pass'])
        for key in ['clarification_required', 'must_inspect']:
            step = copy.deepcopy(self.step);step['expect'].pop(key)
            self.assertIsNone(audit.declared_ambiguity_search_receipt(self.row, step, self.target))

    def test_other_wire_or_factual_failures_remain_fatal(self):
        row = copy.deepcopy(self.row);row['wire_ok'] = False
        outcome = self.result(row=row)
        self.assertFalse(outcome['pass']);self.assertIn('wire_or_guidance', outcome['failures'])
        outcome = audit.audit_row(self.row, self.case, self.step, {**self.review(self.row), 'factual_pass':False}, self.target)
        self.assertFalse(outcome['pass']);self.assertIn('missing_or_failed_factual_review', outcome['failures'])

    def test_fenced_lookalike_cannot_supply_second_hit(self):
        row = copy.deepcopy(self.row)
        document = row['initial_documents']['commons.md']+'\n```markdown\n## History\n```\n'
        row['documents']['commons.md'] = row['initial_documents']['commons.md'] = document
        result = row['tool_results'][0]
        line = max(number for number,text in enumerate(document.splitlines(),1) if text == '## History')
        result['details']['matches'][1] = {'path':'commons.md','line':line,'content':'## History'}
        result['content'] = json.dumps(result['details'])
        self.assertFalse(self.result(row=row,target={**self.target,'input_sha256':audit.digest(document)})['pass'])

    def test_target_manifest_must_match_plan_and_case(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan = Path(temporary)/'plan.json';targets = Path(temporary)/'targets.json'
            plan.write_text(json.dumps({'cases':[self.case]}))
            declaration = {'plan_sha256':audit.digest(plan.read_text()),'targets':[
                {'case_id':self.case['id'],'turn':1,'target':self.target}]}
            targets.write_text(json.dumps(declaration))
            self.assertEqual(len(audit.load_targets(plan,targets)),1)
            for variant in ['hash','case','turn','duplicate']:
                broken = copy.deepcopy(declaration)
                if variant == 'hash':broken['plan_sha256'] = '0'*64
                elif variant == 'case':broken['targets'][0]['case_id'] = 'unknown'
                elif variant == 'turn':broken['targets'][0]['turn'] = True
                else:broken['targets'] *= 2
                targets.write_text(json.dumps(broken))
                with self.subTest(variant=variant), self.assertRaises(AssertionError):audit.load_targets(plan,targets)


if __name__ == '__main__':
    unittest.main()
