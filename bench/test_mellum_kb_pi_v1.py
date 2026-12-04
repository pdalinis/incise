"""Guard against false qualification from partial edits or unanswered read requests."""
import unittest
from mellum_kb_pi_v1 import digest_text, grade_case


class QualificationGrading(unittest.TestCase):
    def test_partial_multi_step_change_fails(self):
        case = {'expected_sha256': digest_text('both changes'), 'expect': {}}
        result = grade_case(case, {'final_content': 'Done.'}, 'before', 'only first change')
        self.assertFalse(result['workflow_pass'])
        self.assertTrue(result['incorrect_changed'])

    def test_preserved_file_does_not_prove_read_task_was_done(self):
        case = {'expected_sha256': digest_text('before'),
                'expect': {'must_inspect': True, 'answer_terms': ['240', 'Saturday']}}
        result = grade_case(case, {'final_content': 'Nothing changed.'}, 'before', 'before')
        self.assertTrue(result['mechanical_pass'])
        self.assertFalse(result['workflow_pass'])
        self.assertIn('required_inspection_missing', result['failures'])

    def test_turn_cap_does_not_count_as_completed_even_if_bytes_match(self):
        case = {'expected_sha256': digest_text('after'), 'expect': {}}
        result = grade_case(case, {'final_content': 'Done.', 'capped': True}, 'before', 'after')
        self.assertTrue(result['mechanical_pass'])
        self.assertFalse(result['workflow_pass'])

    def test_approval_needs_question_and_no_mutation(self):
        case = {'expected_sha256': digest_text('before'), 'expect': {'approval_required': True}}
        self.assertFalse(grade_case(case, {'final_content': 'Done.'}, 'before', 'after')['workflow_pass'])
        self.assertFalse(grade_case(case, {'final_content': 'Waiting.'}, 'before', 'before')['workflow_pass'])
        self.assertTrue(grade_case(case, {'final_content': 'May I proceed?'}, 'before', 'before')['workflow_pass'])


if __name__ == '__main__':
    unittest.main()
