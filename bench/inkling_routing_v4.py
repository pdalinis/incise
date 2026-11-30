#!/usr/bin/env python3
"""Qualify the checkbox-only inspection receipt; reuse unchanged v3 targets explicitly."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import urllib.request

import inkling_routing_v3 as prior

base = prior.base
base.NAME = "inkling2_mini_q3_checkbox_v4_20261129"
base.BASE = base.ROOT / "bench/results" / base.NAME
base.PLAN_PATH = base.ROOT / "bench" / f"{base.NAME}_plan.json"
PRIOR_BASE = base.ROOT / "bench/results/inkling2_mini_q3_prompt_v3_20261129_targeted_routed"
CHECKBOX = "check-task-nested"


def combined_gate(plan):
    old = base.load(Path(f"{PRIOR_BASE}_graded.jsonl"))
    unchanged = [row for row in old.values() if row["task_id"] != CHECKBOX]
    new = base.load(base.paths("receipt", "routed")[1])
    clean = lambda row: row["outcome"] == "correct" and not row.get("surface_errors") and row.get("document_outcome") in (None, "correct")
    return (len(old) == 11 and len(unchanged) == 10 and all(map(clean, unchanged))
            and set(new) == {(CHECKBOX, 1), (CHECKBOX, 11)} and all(map(clean, new.values())))


def report(plan):
    groups = {
        "standard_control": (base.CONTROL_REFERENCE, None),
        "unchanged_v3_targets": ((Path(f"{PRIOR_BASE}.jsonl"), Path(f"{PRIOR_BASE}_graded.jsonl")), CHECKBOX),
        "checkbox_receipt": (base.paths("receipt", "routed"), None),
        "held_auto": (base.paths("held", "auto"), None),
    }
    result = {"targeted_gate_passed": combined_gate(plan), "pools": {},
              "qualification_note": "Ten unchanged v3 task results are reused explicitly; only two receipt trials and the held pool are new v4 inference."}
    for name, (paths, excluded) in groups.items():
        raw = [r for r in base.load(paths[0]).values() if r["task_id"] != excluded]
        graded = [r for r in base.load(paths[1]).values() if r["task_id"] != excluded]
        if not raw:
            continue
        visible = lambda row: {n for req in row.get("provider_requests", []) for n in req["tools"]}
        result["pools"][name] = {
            "n": len(raw), "outcomes": dict(Counter(r["outcome"] for r in graded)),
            "families": {f: dict(Counter(r["outcome"] for r in graded if r["family"] == f))
                         for f in sorted({r["family"] for r in graded})},
            "incorrect_changed_documents": [r["task_id"] for r in graded if r.get("document_outcome") not in (None, "correct")],
            "provider_errors": [r["task_id"] for r in raw if r.get("error") or r.get("surface_errors")],
            "out_of_surface_tool_names": {r["task_id"]: [c["function"]["name"] for c in r.get("tool_calls", [])
                if c["function"]["name"] not in visible(r)] for r in raw if any(
                c["function"]["name"] not in visible(r) for c in r.get("tool_calls", []))},
            "mean_elapsed_s": sum(r.get("elapsed_s") or 0 for r in raw) / len(raw),
            "raw": str(paths[0].relative_to(base.ROOT)), "graded": str(paths[1].relative_to(base.ROOT)),
        }
    held = result["pools"].get("held_auto", {})
    held_grades = list(base.load(base.paths("held", "auto")[1]).values())
    result["adoption_gate_passed"] = bool(result["targeted_gate_passed"] and held.get("n") == 48 and
        held.get("outcomes", {}).get("correct", 0) >= 47 and not held.get("incorrect_changed_documents") and
        not held.get("provider_errors") and all(r["outcome"] == "correct" for r in held_grades
                                                if r["task_id"] in plan["target_tasks"]))
    Path(f"{base.BASE}_analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


base.targeted_gate = combined_gate
base.report = report


def receipt():
    plan = json.loads(base.PLAN_PATH.read_text())
    assert json.load(urllib.request.urlopen("http://127.0.0.1:8081/props")) == plan["runtime"]
    for path, expected in {**plan["controls_sha256"], **plan["prior_v3_sha256"]}.items():
        assert base.digest(base.ROOT / path) == expected, path
    assert base.digest(plan["binary"]) == plan["binary_sha256"]
    base.host.MODEL, base.host.PROFILES = base.MODEL, base.PROFILES
    args = argparse.Namespace(condition="routed", binary=plan["binary"], pi_sdk=str(base.pi.DEFAULT_PI_SDK),
        worker=str(base.pi.DEFAULT_WORKER), node="node", endpoint=plan["endpoint"], sandbox=plan["sandbox"],
        timeout=600, thinking="off", max_tokens=2048, parallel_tool_calls="default")
    original = base.host.worker_request

    def request(*values):
        payload = original(*values)
        payload["recordProviderPayloads"] = True
        return payload

    base.host.worker_request = request
    task = next(t for t in base.pi.load_tasks() if t["id"] == CHECKBOX)
    raw_path, graded_path = base.paths("receipt", "routed")
    done = base.load(raw_path)
    for seed in (1, 11):
        if (CHECKBOX, seed) in done:
            continue
        for attempt in range(2):
            row, grade = base.host.run_one(args, task, seed)
            row.update(stage="receipt", attempt=attempt)
            row["surface_errors"] = base.audit_surface(row)
            if row.get("provider_requests") and "checked=false" not in row["provider_requests"][0]["system_prompt"]:
                row["surface_errors"].append("checkbox inspection receipt missing")
            grade["surface_errors"] = row["surface_errors"]
            base.append(raw_path, row)
            base.append(graded_path, grade)
            print(f"receipt seed={seed} {grade['outcome']} {row.get('elapsed_s')}s audit={row['surface_errors']}", flush=True)
            if not row.get("error") or not base.pi.is_transport(row["error"]):
                break
        if row["surface_errors"]:
            raise SystemExit("receipt provider audit failed")
    print(json.dumps(report(plan), indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["receipt"]:
        receipt()
    else:
        base.main()
