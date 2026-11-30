#!/usr/bin/env python3
"""Measure the one changed whole-table route and finish the untouched reads."""
from collections import Counter
import json
from pathlib import Path
import sys
import urllib.request

import inkling_hermes_64k as prior

base = prior.base
OLD_BASE = base.BASE
base.NAME = "inkling2_mini_q3_hermes_whole_read_v3_20261129"
base.BASE = base.ROOT / "bench/results" / base.NAME
base.PLAN_PATH = base.ROOT / "bench" / f"{base.NAME}_plan.json"
# Preserve the live v2 HOME/cwd; CPU checks still use fresh private UUID roots.
base.host.ROUTED_TABLE_TASKS = base.host.ROUTED_TABLE_TASKS | {"get-whole-table"}
WHOLE = "get-whole-table"


class RoutedReadsMock(base.MockProvider):
    def do_POST(self):
        base.FALLBACK_CALL = None
        super().do_POST()


base.MockProvider = RoutedReadsMock


def load(path):
    if not path.exists():
        return []
    return list(map(json.loads, path.read_text().splitlines()))


def report(plan):
    old = load(Path(f"{OLD_BASE}_graded.jsonl"))
    unchanged = [grade for grade in old if grade["task_id"] != WHOLE]
    new = load(Path(f"{base.BASE}_graded.jsonl"))
    latest = {(grade["task_id"], grade["trial"]): grade for grade in new}
    main = unchanged + [grade for (task_id, seed), grade in latest.items() if seed == 3]
    raw = load(Path(f"{base.BASE}.jsonl"))
    raw_latest = {(row["task_id"], row["seed"]): row for row in raw}
    target_ok = all((WHOLE, seed) in latest and latest[(WHOLE, seed)]["outcome"] == "correct"
        and not latest[(WHOLE, seed)].get("framing_errors") for seed in (3, 13))
    harmful = [grade["task_id"] for grade in main
        if grade.get("document_outcome") not in (None, "correct")]
    errors = [row["task_id"] for row in raw_latest.values()
        if row.get("error") or row.get("framing_errors") or not row.get("provider_requests")]
    result = {
        "scope": "42 unchanged v2 seed-3 edits plus six newly measured v3 seed-3 reads; one extra whole-read replicate at seed 13. Not an independent full holdout.",
        "reused_v2_edits": len(unchanged), "new_unique_trials": len(latest),
        "main_seed3_tasks": len(main), "main_outcomes": dict(Counter(grade["outcome"] for grade in main)),
        "new_outcomes": dict(Counter(grade["outcome"] for grade in latest.values())),
        "changed_task_gate_passed": target_ok,
        "incorrect_changed_documents": harmful, "provider_errors": errors,
        "families": {family: dict(Counter(grade["outcome"] for grade in main if grade["family"] == family))
            for family in sorted({grade["family"] for grade in main})},
    }
    by_task = {grade["task_id"]: grade for grade in main}
    result["adoption_gate_passed"] = bool(target_ok and len(unchanged) == 42 and len(by_task) == 48
        and result["main_outcomes"].get("correct", 0) >= 47 and not harmful and not errors
        and all(by_task[task_id]["outcome"] == "correct" for task_id in plan["target_tasks"]))
    Path(f"{base.BASE}_analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def live(stage):
    plan = json.loads(base.PLAN_PATH.read_text())
    assert Path(f"{base.BASE}_preflight_auto.json").exists()
    assert json.load(urllib.request.urlopen("http://127.0.0.1:8081/props")) == plan["runtime"]
    assert base.pi.sha256_file(plan["binary"]) == plan["binary_sha256"]
    for path, expected in {**plan["task_hashes"], **plan["treatment_hashes"], **plan["control_sha256"]}.items():
        assert base.pi.sha256_file(base.ROOT / path) == expected, path
    if stage == "remaining":
        assert report(plan)["changed_task_gate_passed"]
    base.host.PROFILES[base.PROFILE] = ("auto", "inkling")
    original_environment = base.host.request_environment

    def environment(*args, **kwargs):
        env = original_environment(*args, **kwargs)
        env.pop("INCISE_MODEL_FAMILY", None)
        env["HERMES_DISABLE_LAZY_INSTALLS"] = "1"
        return env

    base.host.request_environment = environment
    base.host.framing_errors = base.discovery_audit
    expected = base.host.route_expectations(Path(plan["route_parity"]))
    runtime = base.configure(plan, plan["endpoint"])
    tasks = [task for task in base.pi.load_tasks()
        if (task["id"] == WHOLE if stage == "targeted" else task["family"].startswith("table-get") and task["id"] != WHOLE)]
    raw_path, grades_path = Path(f"{base.BASE}.jsonl"), Path(f"{base.BASE}_graded.jsonl")
    done = {(row["task_id"], row["seed"]) for row in load(raw_path)}
    for task in tasks:
        for seed in ((3, 13) if stage == "targeted" else (3,)):
            if (task["id"], seed) in done:
                continue
            for attempt in range(2):
                row, grade = base.host.run_one(runtime, task, seed, attempt, expected[task["id"]])
                row["stage"] = stage
                base.append(raw_path, row)
                base.append(grades_path, grade)
                print(f"{stage} {task['id']} seed={seed} {grade['outcome']} {row['elapsed_s']}s audit={row['framing_errors']}", flush=True)
                if not row.get("error") or not base.pi.is_transport(row["error"]):
                    break
            if row["framing_errors"]:
                raise SystemExit("Native integrity audit failed; preserve pool.")
    print(json.dumps(report(plan), indent=2))


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) == 2 else ""
    if stage in ("targeted", "remaining"):
        live(stage)
    elif stage == "report":
        print(json.dumps(report(json.loads(base.PLAN_PATH.read_text())), indent=2))
    else:
        base.main()
