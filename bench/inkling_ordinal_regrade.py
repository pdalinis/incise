#!/usr/bin/env python3
"""Correct one historical routed-read grading omission; never resample."""
from collections import Counter
import json
from pathlib import Path

import hermes_full
from incise_ops import table_get
import pi_composition as pi

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_checkbox_v4_20261129_held_auto"
BASE = ROOT / "bench/results" / NAME


def main():
    plan = json.loads((ROOT / "bench/inkling2_mini_q3_ordinal_read_regrade_20261129_plan.json").read_text())
    for path, expected in plan["original_pool_sha256"].items():
        assert pi.sha256_file(ROOT / path) == expected, path
    raw = list(map(json.loads, Path(f"{BASE}.jsonl").read_text().splitlines()))
    original = list(map(json.loads, Path(f"{BASE}_graded.jsonl").read_text().splitlines()))
    assert len(raw) == len(original) == 48
    corrected = []
    changes = []
    task = next(task for task in pi.load_tasks() if task["id"] == "get-ordinal-table")
    for row, grade in zip(raw, original):
        assert row["task_id"] == grade["task_id"]
        new_grade = dict(grade)
        if row["task_id"] == task["id"]:
            assert row["seed"] == 2 and grade["outcome"] == "malformed" and grade["detail"] == "no read call"
            before = (ROOT / task["fixture"]).read_text()
            assert row["final_document"] == before
            call, result = hermes_full.successful_result(row, "table_query")
            assert call is not None
            report = result["details"]["rows"]
            expected = json.loads(json.dumps(table_get(before, task["ideal_call"]["args"]["table"])))
            assert report == expected, (report, expected)
            outcome, detail = hermes_full.grade_row(task, row, before, row["final_document"])
            assert outcome == "correct", (outcome, detail)
            new_grade.update(outcome=outcome, detail=detail)
            changes.append({"task_id": task["id"], "before": grade, "after": new_grade,
                "independent_oracle_report": expected})
        corrected.append(new_grade)
    assert len(changes) == 1
    output = Path(f"{BASE}_regraded_v1.jsonl")
    with output.open("x") as handle:
        handle.writelines(json.dumps(grade) + "\n" for grade in corrected)
    analysis = {"benchmark_impact": "replay or regrade only; no new inference",
        "original_pool_sha256": plan["original_pool_sha256"],
        "regraded_sha256": pi.sha256_file(output), "changed_grades": changes,
        "n": len(corrected), "outcomes": dict(Counter(grade["outcome"] for grade in corrected)),
        "original_adoption_gate_already_passed": True}
    pi.write_new_json(Path(f"{BASE}_regraded_v1_analysis.json"), analysis)
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
