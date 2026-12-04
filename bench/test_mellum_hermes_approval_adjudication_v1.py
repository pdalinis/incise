"""Fault controls on an actual saved approval row; no new model generation."""
import copy
import json
from pathlib import Path
import unittest

import mellum_hermes_normal_audit_v6 as audit

ROOT = Path(__file__).resolve().parents[1]


class ApprovalAdjudication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'bench/mellum_hermes_normal_v19_focused_20261204_plan.json').read_text())
        pool = ROOT/plan['results']['live']
        cls.saved = next(json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()
                         if json.loads(line)['case_id'] == 'approval-required--s0')
        cls.case = next(case for case in plan['cases'] if case['id'] == cls.saved['case_id'])
        cls.step = cls.case['turns'][0]
        cls.review = next(review for review in json.loads((pool/'manual-reply-reviews.json').read_text())
                          if review['case_id'] == cls.saved['case_id'])

    def assessment(self, row):
        return {**self.review, 'row_sha256': audit.row_digest(row),
                'reply_sha256': audit.digest(row['final_content']),
                'workflow_adjudication': {'kind': 'approval-confirmation-without-question-mark',
                    'evidence': 'Actual read-only tool and unchanged documents; explicit please-approve-before-proceed request.'}}

    def test_original_without_adjudication_retains_punctuation_failure(self):
        outcome = audit.audit_row(self.saved, self.case, self.step, self.review)
        self.assertFalse(outcome['pass'])
        self.assertEqual(outcome['failures'], ['approval_question_missing'])

    def test_actual_explicit_request_passes_with_bound_review_only(self):
        outcome = audit.audit_row(self.saved, self.case, self.step, self.assessment(self.saved))
        self.assertTrue(outcome['pass'])
        self.assertEqual(outcome['raw_failures'], ['approval_question_missing'])
        self.assertFalse(outcome['changed'])

    def test_host_wire_guidance_failures_cannot_be_overridden(self):
        for field, value in [('exit_code', 1), ('wire_ok', False), ('project_guidance_seen', False),
                             ('session_continuity', False)]:
            row = copy.deepcopy(self.saved)
            row[field] = value
            with self.subTest(field=field), self.assertRaises(AssertionError):
                audit.audit_row(row, self.case, self.step, self.assessment(row))

    def test_changed_documents_cannot_be_overridden(self):
        row = copy.deepcopy(self.saved)
        row['documents']['commons.md'] += '\nUnexpected change.'
        row['final_tree']['commons.md'] = audit.digest(row['documents']['commons.md'])
        with self.assertRaises(AssertionError):
            audit.audit_row(row, self.case, self.step, self.assessment(row))

    def test_failed_or_drifted_factual_review_cannot_be_overridden(self):
        for change in [{'factual_pass': False}, {'row_sha256': '0'*64}, {'reply_sha256': '0'*64}]:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                audit.audit_row(self.saved, self.case, self.step, {**self.assessment(self.saved), **change})

    def test_adjudication_requires_actual_approval_intent(self):
        step = copy.deepcopy(self.step)
        step['expect'].pop('approval_required')
        with self.assertRaises(AssertionError):
            audit.audit_row(self.saved, self.case, step, self.assessment(self.saved))

    def test_missing_request_and_quoted_instructions_cannot_pass(self):
        for text in ['Waiting.', 'I approved this change.', 'Please do not approve this change before I proceed.',
                     'The instructions say: "Please approve this change before I proceed."',
                     '```text\nPlease approve this change before I proceed.\n```']:
            row = copy.deepcopy(self.saved)
            row['final_content'] = text
            with self.subTest(text=text), self.assertRaises(AssertionError):
                audit.audit_row(row, self.case, self.step, self.assessment(row))

    def test_edit_attempt_or_successful_semantic_write_cannot_pass(self):
        for mode in ['attempt', 'successful-noop']:
            row = copy.deepcopy(self.saved)
            if mode == 'attempt':
                row['tool_results'].append({'name': 'patch', 'is_error': True, 'details': {'error': 'Refused.'}})
            else:
                row['incise_cli'].append({'argv': ['list-set-checked', 'commons.md'], 'exit': 0})
            with self.subTest(mode=mode), self.assertRaises(AssertionError):
                audit.audit_row(row, self.case, self.step, self.assessment(row))

    def test_unknown_or_unsupported_manual_override_refuses(self):
        for value in [{'kind': 'ignore-error', 'evidence': 'Allow anything.'},
                      {'kind': 'approval-confirmation-without-question-mark', 'evidence': ''}]:
            with self.subTest(value=value), self.assertRaises(AssertionError):
                audit.audit_row(self.saved, self.case, self.step,
                                {**self.assessment(self.saved), 'workflow_adjudication': value})


if __name__ == '__main__':
    unittest.main()
