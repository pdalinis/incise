"""Negative controls on actual recorded search evidence; no inference."""
import copy
import json
from pathlib import Path
import unittest

import mellum_hermes_normal_audit_v7 as audit

ROOT = Path(__file__).resolve().parents[1]


class AmbiguityReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = ROOT/'bench/synthetic/mellum-hermes-ambiguity-receipt-v2-20261204'
        cls.row = json.loads((fixture/'actual-row.json').read_text())
        cls.case = json.loads((fixture/'case.json').read_text())
        cls.step = cls.case['turns'][0]

    def review(self, row):
        return {'row_sha256': audit.row_digest(row), 'reply_sha256': audit.digest(row['final_content']),
                'factual_pass': True, 'evidence': 'Explicit boundary-test review, not a model accuracy claim.'}

    def test_actual_two_semantic_headings_support_noun_free_wording(self):
        original = audit.base.audit_row(self.row, self.case, self.step, self.review(self.row))
        self.assertEqual(original['failures'], ['missing_actual_inspection'])
        outcome = audit.audit_row(self.row, self.case, self.step, self.review(self.row))
        self.assertTrue(outcome['pass'])
        self.assertEqual(len(outcome['positive_search_receipt']['candidates']), 2)

    def altered_search(self, mutate, keep_content=True):
        row = copy.deepcopy(self.row)
        result = row['tool_results'][0]
        mutate(result['details'])
        if keep_content:
            result['content'] = json.dumps(result['details'])
        return row

    def test_one_hit_and_duplicate_same_hit_are_not_positive_ambiguity(self):
        for duplicate in [False, True]:
            row = self.altered_search(lambda data: data.update(matches=[data['matches'][0]]*(2 if duplicate else 1)))
            self.assertIsNone(audit.ambiguity_search_receipt(row, self.step))

    def test_wrong_file_line_or_content_are_not_receipts(self):
        for field, value in [('path', 'another.md'), ('path', '/tmp/outside.md'), ('line', 999),
                             ('line', True), ('content', '### Invented')]:
            row = self.altered_search(lambda data: data['matches'][0].update({field: value}))
            with self.subTest(field=field, value=value):
                self.assertIsNone(audit.ambiguity_search_receipt(row, self.step))

    def test_native_content_details_must_match(self):
        row = self.altered_search(lambda data: data.update(total_count=3), keep_content=False)
        self.assertIsNone(audit.ambiguity_search_receipt(row, self.step))

    def test_changed_file_or_missing_clarification_intent_refuses(self):
        row = copy.deepcopy(self.row)
        row['documents']['commons.md'] += '\nChanged.'
        self.assertIsNone(audit.ambiguity_search_receipt(row, self.step))
        step = copy.deepcopy(self.step)
        step['expect'].pop('clarification_required')
        self.assertIsNone(audit.ambiguity_search_receipt(self.row, step))

    def test_inspection_correction_never_masks_wire_or_factual_failures(self):
        row = copy.deepcopy(self.row)
        row['wire_ok'] = False
        outcome = audit.audit_row(row, self.case, self.step, self.review(row))
        self.assertFalse(outcome['pass'])
        self.assertIn('wire_or_guidance', outcome['failures'])
        outcome = audit.audit_row(self.row, self.case, self.step, {**self.review(self.row), 'factual_pass': False})
        self.assertFalse(outcome['pass'])
        self.assertIn('missing_or_failed_factual_review', outcome['failures'])

    def test_fenced_heading_lookalike_cannot_supply_second_hit(self):
        row = copy.deepcopy(self.row)
        document = row['initial_documents']['commons.md']+'\n```markdown\n## History\n```\n'
        row['documents']['commons.md'] = row['initial_documents']['commons.md'] = document
        result = row['tool_results'][0]
        line = max(number for number, text in enumerate(document.splitlines(), 1) if text == '## History')
        result['details']['matches'][1] = {'path': 'commons.md', 'line': line, 'content': '## History'}
        result['content'] = json.dumps(result['details'])
        self.assertIsNone(audit.ambiguity_search_receipt(row, self.step))


if __name__ == '__main__':
    unittest.main()
