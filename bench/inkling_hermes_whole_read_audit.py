#!/usr/bin/env python3
"""Audit the composite host qualification while retaining its failed control."""
from collections import Counter
import datetime
import json
from pathlib import Path
import shlex
import statistics
import subprocess
import urllib.request

import hermes_full
import inkling_hermes
import inkling_qualification_audit as regrade

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_hermes_whole_read_v3_20261129"
OLD_NAME = "inkling2_mini_q3_hermes_64k_v2_20261129"
BASE = ROOT / "bench/results" / NAME


def rows(name, suffix=""):
    return list(map(json.loads, (ROOT / "bench/results" / f"{name}{suffix}.jsonl").read_text().splitlines()))


def timings(records):
    values = [row["elapsed_s"] for row in records]
    return {"n": len(values), "median_s": statistics.median(values),
        "mean_s": statistics.mean(values), "min_s": min(values), "max_s": max(values)}


def main():
    output = Path(f"{BASE}_audit.json")
    assert not output.exists(), "Preserve earlier audits; choose a new name."
    plan_path = ROOT / "bench" / f"{NAME}_plan.json"
    plan = json.loads(plan_path.read_text())
    activation = json.loads(Path(f"{BASE}_activation.json").read_text())
    assert regrade.digest(plan_path.read_bytes()) == activation["plan_sha256"]
    hermes_full.ROUTED_TABLE_TASKS = hermes_full.ROUTED_TABLE_TASKS | {"get-whole-table"}
    previous, new = rows(OLD_NAME), rows(NAME)
    old_grades, new_grades = rows(OLD_NAME, "_graded"), rows(NAME, "_graded")
    reused = [row for row in previous if row["task_id"] != "get-whole-table"]
    accepted = reused + new
    main_rows = reused + [row for row in new if row["seed"] == 3]
    assert len(reused) == 42 and len(new) == 7 and len(main_rows) == 48
    assert len({row["task_id"] for row in main_rows}) == 48
    expected = hermes_full.route_expectations(Path(plan["route_parity"]))
    errors = {}
    identity_errors = []
    for row in accepted:
        key = f"{row['task_id']}:{row['seed']}"
        issues = inkling_hermes.discovery_audit(row, expected[row["task_id"]], row["condition"])
        if issues:
            errors[key] = issues
        if (row["profile"] != "auto" or row["seed"] not in (3, 13)
                or row["seed"] == 13 and row["task_id"] != "get-whole-table"
                or row["max_tokens"] != 2048 or row["parallel_tool_calls"] is not False
                or row["backend_model"] != "inkling-2-mini-q3"):
            identity_errors.append(key)
    old_plan = json.loads((ROOT / "bench" / f"{OLD_NAME}_plan.json").read_text())
    pinned = {**plan["task_hashes"], **plan["treatment_hashes"],
        **plan["control_sha256"], **old_plan["previous_pools_sha256"]}
    file_errors = [path for path, expected_hash in pinned.items()
        if regrade.digest((ROOT / path).read_bytes()) != expected_hash]
    workspace = Path(plan["hermes_python"]).parents[2] / "workspace"
    host_errors = [path for path, expected_hash in plan["host_source_hashes"].items()
        if regrade.digest((workspace / path).read_bytes()) != expected_hash]
    startup = json.loads((ROOT / "bench/results/inkling2_mini_q3_64k_microbatch_20261129_startup.json").read_text())
    server_log = Path(startup["attempts"][-1]["log"]).read_text()
    backend_errors = [message for message in ("kIOGPUCommandBufferCallbackErrorOutOfMemory",
        "backend is in error state", "llama_process() failed", "failed to compute graph") if message in server_log]
    command = subprocess.check_output(["ps", "-p", str(startup["selected_pid"]), "-o", "command="], text=True)
    argv_matches = shlex.split(command.strip()) == plan["selected_server_argv"]
    runtime_matches = json.load(urllib.request.urlopen("http://127.0.0.1:8081/props")) == plan["runtime"]
    binary_matches = regrade.digest(Path(plan["binary"]).read_bytes()) == plan["binary_sha256"]
    old_regrade = regrade.audit_pool(OLD_NAME, hermes_full, expected=43)
    new_regrade = regrade.audit_pool(NAME, hermes_full, expected=7)
    model_gate = json.loads(Path(f"{BASE}_analysis.json").read_text())["adoption_gate_passed"]
    failed = next(row for row in previous if row["task_id"] == "get-whole-table")
    report = {
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "kind": "Saved-output and native-runtime audit; no new inference. Composite coverage is explicitly separated from new trials.",
        "v2_stopped_pool_regrade": old_regrade, "v3_new_pool_regrade": new_regrade,
        "reused_edit_trials": 42, "new_read_trials_in_main_coverage": 6,
        "extra_changed_read_replicates": 1, "main_task_coverage": 48,
        "failed_control_retained": {"task_id": failed["task_id"], "error": failed["error"],
            "elapsed_s": failed["elapsed_s"], "original_grade": old_grades[-1]},
        "main_coverage_timing": timings(main_rows),
        "all_live_attempt_timing_including_failed_control_and_replicate": timings(previous + new),
        "changed_task_timings": {str(row["seed"]): row["elapsed_s"] for row in new if row["task_id"] == "get-whole-table"},
        "surface_errors": errors, "identity_errors": identity_errors,
        "pinned_file_mismatches": file_errors, "host_source_mismatches": host_errors,
        "server_argv_matches_plan": argv_matches, "runtime_matches_plan": runtime_matches,
        "binary_matches_plan": binary_matches, "backend_errors_during_run": backend_errors,
        "model_adoption_gate_passed": model_gate,
        "end_of_run_memory_observation": subprocess.run(["memory_pressure", "-Q"],
            text=True, capture_output=True, check=True).stdout.strip(),
        "native_bridge_tools": sorted(inkling_hermes.DISCOVERY_TOOLS),
        "accepted_trial_errors": dict(Counter(str(row["error"]) for row in accepted if row.get("error"))),
    }
    report["passed"] = bool(not any((errors, identity_errors, file_errors, host_errors, backend_errors,
        old_regrade["regrade_or_hash_mismatches"], new_regrade["regrade_or_hash_mismatches"],
        old_regrade["incorrect_changed_documents"], new_regrade["incorrect_changed_documents"],
        report["accepted_trial_errors"])) and argv_matches and runtime_matches and binary_matches and model_gate)
    regrade.pi.write_new_json(output, report)
    print(json.dumps(report, indent=2))
    assert report["passed"], report


if __name__ == "__main__":
    main()
