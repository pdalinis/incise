#!/usr/bin/env python3
"""Preregistered Inkling routing transfer through the actual Pi integration."""
import argparse
from collections import Counter
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.request

import ornith_full as host
import pi_composition as pi

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_routing_v1_20261129"
PLAN_PATH = ROOT / "bench" / f"{NAME}_plan.json"
BASE = ROOT / "bench/results" / NAME
PROFILES = {"standard": "standard", "routed": "safe-routed", "auto": "auto"}
CONTROL_REFERENCE = None
MODEL = {
    "id": "inkling-2-mini-q3", "name": "Inkling 2 Mini Q3",
    "reasoning": False, "contextWindow": 32768, "maxTokens": 2048,
    "samplingParams": {
        "temperature": 0.6, "top_p": 0.95, "top_k": 0, "min_p": 0.0,
        "repeat_penalty": 1.0, "presence_penalty": 0.0,
        "reasoning_effort": "none",
    },
    "compat": {"supportsDeveloperRole": False, "supportsReasoningEffort": False},
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def paths(stage, condition):
    if stage == "targeted" and condition == "standard" and CONTROL_REFERENCE is not None:
        return CONTROL_REFERENCE
    return (Path(f"{BASE}_{stage}_{condition}.jsonl"),
            Path(f"{BASE}_{stage}_{condition}_graded.jsonl"))


def load(path):
    if not path.exists():
        return {}
    return {(r["task_id"], r["trial"]): r for r in
            (json.loads(line) for line in path.read_text().splitlines())}


def append(path, row):
    with path.open("a") as handle:
        handle.write(json.dumps(row) + "\n")


def targeted_gate(plan):
    control = load(paths("targeted", "standard")[1])
    treatment = load(paths("targeted", "routed")[1])
    expected = {(task, 1) for task in plan["target_tasks"]}
    return (set(control) == set(treatment) == expected
            and all(row["outcome"] == "correct" and
                    row.get("document_outcome") in (None, "correct") and
                    not row.get("surface_errors")
                    for row in treatment.values()))


def audit_surface(row):
    errors = []
    requests = row.get("provider_requests") or []
    if not requests:
        return ["no provider request captured"]
    first = requests[0]["tools"]
    if row["condition"] == "standard":
        if sorted(first) != sorted(host.STANDARD_TOOLS):
            errors.append(f"standard surface changed: {first}")
    elif len(first) != 1 and sorted(first) != sorted(host.STANDARD_TOOLS):
        errors.append(f"unexpected routed surface: {first}")
    for request in requests:
        payload = request["payload"]
        if payload.get("model") != MODEL["id"]:
            errors.append("wrong provider model")
        if payload.get("reasoning_effort") != "none":
            errors.append("native reasoning effort not transmitted")
        if payload.get("seed") != row["seed"]:
            errors.append("seed not transmitted")
    routed = [result for result in row.get("tool_results", [])
              if (result.get("details") or {}).get("route") and not result.get("is_error")]
    if len(routed) > 1:
        errors.append("more than one successful routed invocation")
    return errors


def report(plan):
    report = {"targeted_gate_passed": targeted_gate(plan), "pools": {}}
    standard_grades = load(paths("targeted", "standard")[1])
    report["unpaired_control_transport_tasks"] = [r["task_id"] for r in standard_grades.values()
                                                   if r["outcome"] == "transport"]
    for stage, condition in [("targeted", "standard"), ("targeted", "routed"), ("held", "auto")]:
        raw_path, grade_path = paths(stage, condition)
        rows, grades = list(load(raw_path).values()), list(load(grade_path).values())
        if not rows:
            continue
        captured = [r for r in rows if r.get("elapsed_s") is not None]
        attempts = [json.loads(line) for line in raw_path.read_text().splitlines()]
        report["pools"][f"{stage}_{condition}"] = {
            "n": len(rows), "outcomes": dict(Counter(r["outcome"] for r in grades)),
            "recorded_attempts": len(attempts),
            "transport_attempts": [r["task_id"] for r in attempts if r.get("error") and pi.is_transport(r["error"])],
            "families": {family: dict(Counter(r["outcome"] for r in grades if r["family"] == family))
                         for family in sorted({r["family"] for r in grades})},
            "incorrect_changed_documents": [r["task_id"] for r in grades
                if r.get("document_outcome") not in (None, "correct")],
            "surface_errors": [r["task_id"] for r in rows if r.get("surface_errors")],
            "timing_sample_n": len(captured),
            "mean_elapsed_s": sum(r["elapsed_s"] for r in captured) / len(captured) if captured else None,
            "mean_completion_tokens": sum(r.get("completion_tokens") or 0 for r in captured) / len(captured) if captured else None,
        }
    held = report["pools"].get("held_auto", {})
    held_grades = list(load(paths("held", "auto")[1]).values())
    report["adoption_gate_passed"] = bool(
        report["targeted_gate_passed"] and held.get("n") == 48 and
        held.get("outcomes", {}).get("correct", 0) >= 47 and
        not held.get("incorrect_changed_documents") and not held.get("surface_errors") and
        all(r["outcome"] == "correct" for r in held_grades if r["task_id"] in plan["target_tasks"]))
    Path(f"{BASE}_analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["probe", "targeted", "held", "report"])
    args = parser.parse_args()
    plan = json.loads(PLAN_PATH.read_text())
    host.MODEL, host.PROFILES = MODEL, PROFILES
    runtime = json.load(urllib.request.urlopen("http://127.0.0.1:8081/props"))
    assert runtime == plan["runtime"], "runtime changed since preregistration"
    assert digest(plan["binary"]) == plan["binary_sha256"]
    for path, expected in plan["task_hashes"].items():
        assert digest(ROOT / path) == expected
    if args.stage == "report":
        print(json.dumps(report(plan), indent=2))
        return
    if args.stage == "held" and not targeted_gate(plan):
        raise SystemExit("targeted gate must pass before held evaluation")
    runtime_args = argparse.Namespace(
        condition="routed", binary=plan["binary"], pi_sdk=str(pi.DEFAULT_PI_SDK),
        worker=str(pi.DEFAULT_WORKER), node="node", endpoint=plan["endpoint"],
        sandbox=plan.get("sandbox", f"/private/tmp/incise-{NAME}"), timeout=600, thinking="off",
        max_tokens=2048, parallel_tool_calls="default")
    original_request = host.worker_request

    def request(*values):
        result = original_request(*values)
        result["recordProviderPayloads"] = True
        return result

    host.worker_request = request
    if args.stage == "probe":
        sandbox = host.reset_sandbox(runtime_args.sandbox)
        payload = request(runtime_args, None, 1, "")
        payload["mode"] = "probe"
        result = host.call_worker(runtime_args, payload)
        assert sorted(result["activeTools"]) == sorted(host.STANDARD_TOOLS)
        output = {"created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "runtime": runtime, "model": MODEL, "probe": result,
                  "harness_sha256": digest(__file__), "plan_sha256": digest(PLAN_PATH),
                  "pi_worker_sha256": digest(pi.DEFAULT_WORKER)}
        pi.write_new_json(Path(f"{BASE}_preflight.json"), output)
        print("Actual Pi SDK and production extension loaded; eight-tool initial surface verified.")
        return
    tasks = pi.load_tasks()
    if args.stage == "targeted":
        tasks = [task for task in tasks if task["id"] in plan["target_tasks"]]
    seed = 1 if args.stage == "targeted" else 2
    for condition in (["standard", "routed"] if args.stage == "targeted" else ["auto"]):
        runtime_args.condition = condition
        raw_path, grade_path = paths(args.stage, condition)
        done = load(raw_path)
        for index, task in enumerate(tasks, 1):
            if (task["id"], seed) in done:
                continue
            for attempt in range(2):
                row, graded = host.run_one(runtime_args, task, seed)
                row.update(stage=args.stage, attempt=attempt)
                row["surface_errors"] = audit_surface(row)
                graded["surface_errors"] = row["surface_errors"]
                append(raw_path, row)
                append(grade_path, graded)
                print(f"{condition} {index}/{len(tasks)} {task['id']} {graded['outcome']} "
                      f"{row.get('elapsed_s')}s audit={row['surface_errors']}", flush=True)
                if not row.get("error") or not pi.is_transport(row["error"]):
                    break
            if row["surface_errors"] and not (row.get("error") and pi.is_transport(row["error"])):
                raise SystemExit("provider audit failed; preserve pool and investigate")
        print(json.dumps(report(plan), indent=2), flush=True)


if __name__ == "__main__":
    main()
