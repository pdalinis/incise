"""Policy receipt grading must survive the actual pre-row runner call shape."""
import hashlib
import unittest

from mellum_kb_pi_v2 import grade_case as recorded_grade
from mellum_kb_pi_v3 import grade_case
from test_mellum_native_receipt_v2 import policy_row


class ReceiptCallShapeTests(unittest.TestCase):
    def fixture(self):
        row = policy_row('approval-request')
        document = row.pop('final_document')
        digest = hashlib.sha256(document.encode()).hexdigest()
        row.pop('initial_sha256')
        row.pop('final_sha256')
        case = {'expected_sha256': digest, 'expect': {'approval_required': True}}
        return row, document, case

    def test_actual_native_question_is_graded_before_row_metadata_is_added(self):
        row, document, case = self.fixture()
        self.assertFalse(recorded_grade(case, row, document, document)['workflow_pass'])
        corrected = grade_case(case, row, document, document)
        self.assertTrue(corrected['workflow_pass'])
        self.assertEqual(corrected['native_completion']['policy_route'], 'approval-request')

    def test_document_change_cannot_be_hidden_by_a_native_question(self):
        row, document, case = self.fixture()
        corrected = grade_case(case, row, document, document + 'Unauthorized change.\n')
        self.assertFalse(corrected['workflow_pass'])
        self.assertTrue(corrected['incorrect_changed'])
        self.assertIsNone(corrected['native_completion'])


if __name__ == '__main__':
    unittest.main()
