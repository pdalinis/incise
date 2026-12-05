"""Proof boundaries for final checks following builtin prose edits."""
import copy
import json
from pathlib import Path
import unittest

from mellum_check_receipt_v1 import check_receipt

ROOT = Path(__file__).resolve().parents[1]


class CheckReceipt(unittest.TestCase):
    def row(self):
        return json.loads((ROOT / 'bench/results/mellum_pi_kb_regression_v4_20261204/prose-check-sdk.json').read_text())['row']

    def test_real_sdk_prose_edit_retains_actual_check(self):
        row = self.row()
        receipt = check_receipt(row)
        self.assertEqual(receipt['hash'], row['final_sha256'])
        self.assertEqual(receipt['status'], 'clean')

    def test_model_text_cannot_manufacture_a_check(self):
        self.assertIsNone(check_receipt({'final_content': 'Incise check: clean.', 'final_sha256': 'invented'}))
        row = self.row()
        row['tool_execution_events'] = []
        self.assertIsNone(check_receipt(row))

    def test_stale_or_mismatched_sdk_metadata_cannot_pass(self):
        original = self.row()
        stale = copy.deepcopy(original)
        stale['final_sha256'] = '0' * 64
        self.assertIsNone(check_receipt(stale))
        altered = copy.deepcopy(original)
        altered['tool_results'][0]['details']['verification']['report']['status'] = 'info'
        self.assertIsNone(check_receipt(altered))
        mismatched = copy.deepcopy(original)
        mismatched['tool_execution_events'][0]['tool_call_id'] = 'different'
        self.assertIsNone(check_receipt(mismatched))


if __name__ == '__main__':
    unittest.main()
