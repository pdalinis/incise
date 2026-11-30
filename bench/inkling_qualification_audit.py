#!/usr/bin/env python3
"""Regrade saved Inkling host trials without inference or fixture mutations."""
from collections import Counter
import datetime
import hashlib
import json
from pathlib import Path
import statistics
import urllib.request

import hermes_full
import ornith_full
import pi_composition as pi

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "bench/results"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audit_pool(name, host, *, exclude=None, expected=None, grades_name=None):
    raw_path = RESULTS / f"{name}.jsonl"
    grades_path = RESULTS / f"{grades_name or name + '_graded'}.jsonl"
    raw = list(map(json.loads, raw_path.read_text().splitlines()))
    grades = list(map(json.loads, grades_path.read_text().splitlines()))
    tasks = {task["id"]: task for task in pi.load_tasks()}
    assert len(raw) == len(grades), name
    latest = {}
    errors = []
    for index, (row, recorded) in enumerate(zip(raw, grades)):
        key = row["task_id"], row["seed"]
        assert key == (recorded["task_id"], recorded["trial"]), (name, index)
        if key[0] == exclude:
            continue
        task = tasks[key[0]]
        before = (ROOT / task["fixture"]).read_bytes()
        after = row["final_document"].encode()
        outcome, detail = host.grade_row(task, row, before.decode(), after.decode())
        document_outcome = None
        if after != before:
            document_outcome, _ = pi.check_result(task, before.decode(), after.decode(), None)
        for field, actual, wanted in (
            ("initial_sha256", digest(before), row["initial_sha256"]),
            ("final_sha256", digest(after), row["final_sha256"]),
            ("outcome", outcome, recorded["outcome"]),
            ("detail", detail, recorded["detail"]),
            ("document_outcome", document_outcome, recorded.get("document_outcome")),
        ):
            if actual != wanted:
                errors.append({"attempt_index": index, "task_id": key[0], "field": field})
        latest[key] = (row, recorded)
    if expected is not None:
        assert len(latest) == expected, (name, len(latest), expected)
    durations = [row["elapsed_s"] for row, _ in latest.values() if row.get("elapsed_s") is not None]
    return {
        "attempts": sum(row["task_id"] != exclude for row in raw),
        "unique_trials": len(latest),
        "regrade_or_hash_mismatches": errors,
        "latest_outcomes": dict(Counter(grade["outcome"] for _, grade in latest.values())),
        "incorrect_changed_documents": [key[0] for key, (_, grade) in latest.items()
            if grade.get("document_outcome") not in (None, "correct")],
        "median_elapsed_s": statistics.median(durations) if durations else None,
        "mean_elapsed_s": statistics.mean(durations) if durations else None,
        "artifact_sha256": {str(path.relative_to(ROOT)): digest(path.read_bytes())
            for path in (raw_path, grades_path)},
    }


def main():
    output = RESULTS / "inkling2_mini_q3_host_qualification_20261129_audit.json"
    assert not output.exists(), "Preserve the previous audit; use a new named report."
    pools = {
        "unchanged_v3_targets": audit_pool("inkling2_mini_q3_prompt_v3_20261129_targeted_routed",
            ornith_full, exclude="check-task-nested", expected=10),
        "checkbox_receipt": audit_pool("inkling2_mini_q3_checkbox_v4_20261129_receipt_routed",
            ornith_full, expected=2),
        "pi_held_auto": audit_pool("inkling2_mini_q3_checkbox_v4_20261129_held_auto",
            ornith_full, expected=48),
        "pi_held_regraded": audit_pool("inkling2_mini_q3_checkbox_v4_20261129_held_auto",
            hermes_full, expected=48,
            grades_name="inkling2_mini_q3_checkbox_v4_20261129_held_auto_regraded_v1"),
        "hermes_startup_failures_not_model_trials": audit_pool("inkling2_mini_q3_hermes_v1_20261129",
            hermes_full, expected=7),
    }
    plan = json.loads((ROOT / "bench/inkling2_mini_q3_checkbox_v4_20261129_plan.json").read_text())
    hermes_plan = json.loads((ROOT / "bench/inkling2_mini_q3_hermes_v1_20261129_plan.json").read_text())
    activation = json.loads((RESULTS / "inkling2_mini_q3_checkbox_v4_20261129_activation.json").read_text())
    deferral = json.loads((RESULTS / "inkling2_mini_q3_hermes_v1_20261129_deferral.json").read_text())
    pinned = {**activation["sources"], **hermes_plan["task_hashes"],
        **hermes_plan["treatment_hashes"], **plan["controls_sha256"], **plan["prior_v3_sha256"],
        **deferral["sources"]}
    mismatches = [path for path, expected in pinned.items()
        if digest((ROOT / path).read_bytes()) != expected]
    runtime_matches = json.load(urllib.request.urlopen("http://127.0.0.1:8081/props")) == plan["runtime"]
    binary_matches = digest(Path(plan["binary"]).read_bytes()) == plan["binary_sha256"]
    report = {"recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "kind": "Read-only saved-output regrade and file-hash verification; no inference or fixture writes.",
        "pinned_file_mismatches": mismatches, "runtime_matches_plan": runtime_matches,
        "binary_matches_plan": binary_matches,
        "host_scope": "Pi qualified; Hermes initialization failures are not model trials and auto remains deferred.",
        "pools": pools}
    pi.write_new_json(output, report)
    assert not mismatches and runtime_matches and binary_matches, report
    assert all(not pool["regrade_or_hash_mismatches"] for pool in pools.values()), report
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
