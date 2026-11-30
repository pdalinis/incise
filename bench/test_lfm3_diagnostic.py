#!/usr/bin/env python3
"""Test the audit's narrow allowlist and the dependent checkpoint analysis."""
import copy
import unittest

import lfm3_diagnostic as diagnostic


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = {t["id"]: t for t in diagnostic.original.composition.load_tasks()}

    def before(self, task_id):
        return diagnostic.original.composition.read_text(diagnostic.ROOT / self.tasks[task_id]["fixture"])

    def grade(self, task_id, before, after, row=None):
        return diagnostic.audit_grade(self.tasks[task_id], row or {}, before, after)

    def test_empty_string_is_allowed_but_embedded_quote_characters_are_not(self):
        before = self.before("clear-title")
        after = before.replace('title: "Rich frontmatter"', 'title: ""')
        self.assertEqual(self.grade("clear-title", before, after)["outcome"], "correct")
        contaminated = before.replace('title: "Rich frontmatter"', 'title: "\\\"\\\""')
        self.assertNotEqual(self.grade("clear-title", before, contaminated)["outcome"], "correct")

    def test_audit_does_not_license_sibling_changes_or_duplicate_keys(self):
        before = self.before("clear-title")
        blank = before.replace('title: "Rich frontmatter"', 'title: ""')
        sibling_change = blank.replace("draft: false", "draft: true")
        duplicate = blank.replace('title: ""', 'title: ""\ntitle: ""')
        for after in (sibling_change, duplicate):
            self.assertNotEqual(self.grade("clear-title", before, after)["outcome"], "correct")

    def test_quoted_release_date_and_new_key_position_are_allowed(self):
        before = self.before("release-bump")
        for value in ('2026-09-12', '"2026-09-12"', "'2026-09-12'"):
            after = before.replace("version: 0.4.1", f"version: 0.5.0\nreleased: {value}")
            self.assertEqual(self.grade("release-bump", before, after)["outcome"], "correct")

    def test_release_audit_refuses_literal_quotes_and_changed_body(self):
        before = self.before("release-bump")
        good = before.replace("version: 0.4.1", 'version: 0.5.0\nreleased: "2026-09-12"')
        escaped = good.replace('released: "2026-09-12"', 'released: "\\\"2026-09-12\\\""')
        for after in (escaped, good + "extra\n"):
            self.assertNotEqual(self.grade("release-bump", before, after)["outcome"], "correct")

    def test_rate_limits_accepts_exact_first_child_and_rejects_wrong_parent(self):
        task = self.tasks["insert-nested-ratelimits"]
        before = self.before(task["id"])
        calls = copy.deepcopy(diagnostic.original.ceiling._ideal_calls(task))
        calls[0]["args"]["position"] = "first-child"
        after = before
        for call in calls:
            after, error = diagnostic.original.incise_ops.apply_op(after, call["op"], call["args"])
            self.assertIsNone(error)
        self.assertEqual(self.grade(task["id"], before, after)["outcome"], "correct")
        wrong_parent = after.replace("#### Rate limits", "## Rate limits")
        self.assertNotEqual(self.grade(task["id"], before, wrong_parent)["outcome"], "correct")

    def test_no_audit_acceptance_can_hide_an_off_target_write(self):
        before = self.before("clear-title")
        after = before.replace('title: "Rich frontmatter"', 'title: ""')
        row = {"off_target_files": ["other.md"]}
        self.assertTrue(self.grade("clear-title", before, after, row)["harmful"])

    def test_narrow_ideals_do_not_leave_broad_action_fields(self):
        for task in diagnostic.load_tasks():
            for call in diagnostic.narrow_ideal(task):
                self.assertNotIn("action", call["arguments"])
                if call["name"] == "section_insert":
                    self.assertIn("parent", call["arguments"])
                    self.assertNotIn("section", call["arguments"])

    def test_normalizing_snapshot_preserves_call_arguments_and_tool_errors(self):
        messages = [
            {"role": "assistant", "content": [
                {"type": "thinking", "thinking": "Inspect exact item text."},
                {"type": "toolCall", "id": "one", "name": "list_get", "arguments": {"path": "a.md"}}],
             "usage": {"input": 100, "output": 20}, "stopReason": "toolUse"},
            {"role": "toolResult", "toolCallId": "one", "toolName": "list_get",
             "isError": True, "content": [{"type": "text", "text": "missing item"}]}]
        row = diagnostic.normalize_messages(messages)
        self.assertEqual(row["completion_tokens"], 20)
        self.assertTrue(row["tool_results"][0]["is_error"])
        self.assertEqual(row["tool_calls"][0]["function"]["name"], "list_get")

    def test_profile_comparison_uses_only_matching_task_seed_pairs(self):
        result = diagnostic.comparison({("a", 201): True, ("b", 201): True}, {("a", 201): False})
        self.assertEqual(result["pairs"], 1)
        self.assertEqual(result["left_only_correct"], 1)

    def test_provider_prompt_validation_accepts_pi_text_parts_without_relaxing_content(self):
        task = diagnostic.load_tasks()[0]
        payload = {"model": diagnostic.original.MODEL_ID, "seed": 201, "max_tokens": 8192,
                   "tools": [{"function": {"name": name}} for name in diagnostic.tools_for("standard")],
                   "messages": [{"role": "user", "content": [{"type": "text", "text": diagnostic.original.prompt_for(task)}]}],
                   **diagnostic.original.SAMPLING}
        self.assertEqual(diagnostic.verify_requests([payload], task, "standard", 201), [])
        payload["messages"][0]["content"][0]["text"] += "extra"
        self.assertIn("user prompt changed", diagnostic.verify_requests([payload], task, "standard", 201))

    def test_checkpoint_request_counts_include_an_unfinished_generation(self):
        task = diagnostic.load_tasks()[0]
        before = self.before(task["id"])
        snapshot = {"messages": [], "final_document": before, "fixture_missing": False,
                    "off_target_files": [], "elapsed_s": 1800, "completed_turn_events": 3}
        checkpoint = diagnostic.endpoint(task, snapshot, before, 8, [{}, {}, {}, {}], "wall_timeout")
        self.assertEqual(checkpoint["actual_requests"], 4)
        self.assertEqual(checkpoint["completed_turn_events"], 3)


if __name__ == "__main__":
    unittest.main()
