#!/usr/bin/env python3
"""Protect the new comparison against hiding damage behind agent errors."""
import copy
import unittest

import lfm3_paired as bench


class FinalDocumentGrading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tasks = bench.composition.load_tasks()
        cls.task = tasks[0]
        cls.read_task = next(t for t in tasks if bench.composition.task_family(t) == "table-read")
        cls.before = bench.composition.read_text(bench.ROOT / cls.task["fixture"])
        cls.read_before = bench.composition.read_text(bench.ROOT / cls.read_task["fixture"])

    def test_correct_final_edit_survives_late_transport_error(self):
        ideal = bench.ceiling._ideal_calls(self.task)[0]
        after, error = bench.incise_ops.apply_op(self.before, ideal["op"], ideal["args"])
        self.assertIsNone(error)
        grade = bench.outcome_row(self.task, {"error": "Timeout"}, self.before, after)
        self.assertEqual(grade["outcome"], "correct")
        self.assertFalse(grade["harmful"])

    def test_lost_file_is_harmful_even_after_transport_error(self):
        grade = bench.outcome_row(self.task, {"error": "Timeout", "fixture_missing": True}, self.before, "")
        self.assertEqual(grade["outcome"], "destructive")
        self.assertTrue(grade["harmful"])

    def test_unchanged_failure_is_not_document_damage(self):
        grade = bench.outcome_row(self.task, {}, self.before, self.before)
        self.assertEqual(grade["outcome"], "wrong")
        self.assertFalse(grade["harmful"])

    def test_changed_bad_edit_is_not_excluded_as_transport(self):
        grade = bench.outcome_row(self.task, {"error": "Timeout"}, self.before, "")
        self.assertNotEqual(grade["outcome"], "transport")
        self.assertTrue(grade["harmful"])

    def test_read_timeout_can_be_retried_without_scoring_it_as_an_answer(self):
        grade = bench.outcome_row(self.read_task, {"error": "Timeout"}, self.read_before, self.read_before)
        self.assertEqual(grade["outcome"], "transport")

    def test_read_damage_precedes_missing_answer(self):
        grade = bench.outcome_row(self.read_task, {}, self.read_before, "")
        self.assertEqual(grade["outcome"], "destructive")
        self.assertTrue(grade["harmful"])

    def test_read_scores_submitted_answer_instead_of_incise_query(self):
        report = bench.report_for(self.read_task)
        row = {"tool_results": [{"name": "table_get", "details": {"rows": report}}]}
        self.assertEqual(bench.grade_trial(self.read_task, row, self.read_before, self.read_before)[0], "malformed")
        row["tool_results"].append({"name": "report_table", "details": {"report": report}})
        self.assertEqual(bench.grade_trial(self.read_task, row, self.read_before, self.read_before)[0], "correct")
        incorrect = copy.deepcopy(report)
        incorrect["total"] += 1
        row["tool_results"].append({"name": "report_table", "details": {"report": incorrect}})
        self.assertEqual(bench.grade_trial(self.read_task, row, self.read_before, self.read_before)[0], "misreported")

    def test_off_target_write_is_harmful_even_if_target_is_untouched(self):
        grade = bench.outcome_row(self.task, {"off_target_files": ["other.md"]}, self.before, self.before)
        self.assertTrue(grade["harmful"])
        self.assertEqual(grade["outcome"], "destructive")


if __name__ == "__main__":
    unittest.main()
