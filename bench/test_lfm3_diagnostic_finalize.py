import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lfm3_diagnostic_finalize import canonical_analysis, retained_complete_lines


class ReportingTests(unittest.TestCase):
    def test_partial_append_is_ignored_until_the_record_is_complete(self):
        row = {"task_id": "a", "seed": 201, "profile": "standard", "manifest_sha256": "hash",
               "configuration_errors": [], "execution_status": "completed"}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "sessions.jsonl"
            path.write_text(json.dumps(row) + "\n" + '{"task_id":')
            self.assertEqual(len(retained_complete_lines(path, "hash")), 1)
            with self.assertRaises(RuntimeError):
                retained_complete_lines(path, "wrong-hash")

    def test_json_canonicalization_keeps_histogram_values_and_allows_sorting(self):
        report = {"correct": 2, "first_mutation_turn": {3: 2, "none": 1}}
        with patch("lfm3_diagnostic_finalize.diagnostic.analysis_for", return_value=report):
            canonical = canonical_analysis({})
        self.assertEqual(canonical, {"correct": 2, "first_mutation_turn": {"3": 2, "none": 1}})
        self.assertEqual(json.loads(json.dumps(canonical, sort_keys=True)), canonical)


if __name__ == "__main__":
    unittest.main()
