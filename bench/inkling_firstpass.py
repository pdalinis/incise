#!/usr/bin/env python3
"""Execute the preregistered Inkling first-attempt comparison, without tuning."""
import copy
from collections import Counter, defaultdict
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

import armb
import armc
import grade
import runner

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_firstpass_20261129"
PLAN = json.loads((ROOT / "bench" / f"{NAME}_plan.json").read_text())
BASE = ROOT / "bench/results" / NAME
BINARY = PLAN["binary"]
CAPTURE = []
ORIGINAL_CALL = runner.call


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def append(path, row):
    with path.open("a") as handle:
        handle.write(json.dumps(row) + "\n")
        handle.flush()


def call(endpoint, payload):
    request = copy.deepcopy(payload)
    request.update(PLAN["sampling"], model=PLAN["model"])
    started = now()
    try:
        response, elapsed = ORIGINAL_CALL(endpoint, request, timeout=300)
    except Exception as exc:
        CAPTURE.append({"started_at": started, "request": request, "error": repr(exc)})
        raise
    CAPTURE.append({"started_at": started, "request": request,
                    "response": response, "elapsed_s": elapsed})
    return response, elapsed


def strict_edit(task, row):
    """Audit final changed files so a separate refusal cannot hide damage."""
    if task["family"].startswith("table-get"):
        return None
    with armc.Sandbox(task) as sandbox:
        before = sandbox.read()
        for item in row.get("tool_calls") or []:
            fn = item.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
                if fn.get("name") in armb.READS:
                    armc.execute_read(BINARY, sandbox, fn["name"], args)
                else:
                    op, args = armb.normalize(fn.get("name"), args)
                    armc.execute(BINARY, sandbox, op, args)
            except Exception:
                pass  # Historical grader separately reports malformed/refused calls.
        after = sandbox.read()
    return {"changed": before != after,
            "outcome": grade.check_result(task, before, after)[0] if before != after else None}


def main():
    armc.call = call
    tasks = []
    for family in PLAN["task_hashes"]:
        path = ROOT / f"bench/tasks/{family}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == PLAN["task_hashes"][family]
        tasks.extend((family, task) for task in json.loads(path.read_text())["tasks"])
    assert hashlib.sha256(Path(BINARY).read_bytes()).hexdigest() == PLAN["binary_sha256"]
    props = json.load(urllib.request.urlopen("http://127.0.0.1:8081/props"))
    assert props == PLAN["runtime"], "runtime changed since preregistration"
    raw = Path(str(BASE) + ".jsonl")
    graded_path = Path(str(BASE) + "_graded.jsonl")
    done = {}
    if raw.exists():
        for line in raw.read_text().splitlines():
            row = json.loads(line)
            done[(row["arm"], row["task_id"])] = row
    manifest = {"started_at": now(), "plan_sha256": hashlib.sha256(
        (ROOT / "bench" / f"{NAME}_plan.json").read_bytes()).hexdigest(),
        "execution_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    manifest_path = Path(str(BASE) + "_manifest.json")
    if not manifest_path.exists():
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    failures = 0
    for family, task in tasks:
        arms = ["incise"] if family == "tables_read" else ["direct", "incise"]
        for arm in arms:
            key = arm, task["id"]
            if key in done and not done[key].get("error"):
                continue
            for attempt in range(2):
                CAPTURE.clear()
                row = {"arm": arm, "family": family, "task_id": task["id"],
                       "trial": 0, "attempt": attempt, "started_at": now(), "error": None}
                try:
                    if arm == "incise":
                        row.update(armc.run_trial(PLAN["endpoint"], BINARY, task, "compose_5", 0, 1))
                        row["scheme"] = "compose_5"
                        outcome, detail = armc.grade_one(task, row, BINARY)
                        row["final_document_audit"] = strict_edit(task, row)
                    else:
                        response, elapsed = call(PLAN["endpoint"], runner.build_payload(task, "reasoning_off", 0))
                        row.update(runner.record(response, elapsed))
                        row["condition"] = "reasoning_off"
                        outcome, detail = grade.grade_one(task, row)
                    failures = 0
                except Exception as exc:
                    row["error"] = repr(exc)
                    outcome, detail = "transport_or_harness_error", repr(exc)
                    failures += 1
                row["transport"] = copy.deepcopy(CAPTURE)
                row["prompt_tokens"] = sum(x.get("response", {}).get("usage", {}).get("prompt_tokens", 0) for x in CAPTURE)
                row["n_tool_calls"] = len(row.get("tool_calls") or [])
                row["outcome"], row["detail"] = outcome, detail
                append(raw, row)
                append(graded_path, {k: row.get(k) for k in (
                    "arm", "family", "task_id", "trial", "attempt", "error", "outcome", "detail",
                    "final_document_audit", "n_tool_calls", "elapsed_s", "completion_tokens", "prompt_tokens")})
                done[key] = row
                print(f"{len(done):2}/90 {arm:6} {task['id']:30} {outcome:22} "
                      f"{row.get('elapsed_s', 0):6}s {row.get('completion_tokens', 0):5} tokens", flush=True)
                if not row["error"]:
                    break
                if failures >= 3:
                    raise RuntimeError("three consecutive transport/harness failures")
    assert len(done) == 90
    assert not armc.HASH_MISMATCHES, armc.HASH_MISMATCHES
    summaries = {}
    for arm in ("direct", "incise"):
        rows = [r for r in done.values() if r["arm"] == arm]
        families = defaultdict(Counter)
        for row in rows:
            families[row["family"]][row["outcome"]] += 1
        summaries[arm] = {"n": len(rows), "outcomes": dict(Counter(r["outcome"] for r in rows)),
                          "families": {k: dict(v) for k, v in families.items()},
                          "completion_tokens": sum(r.get("completion_tokens") or 0 for r in rows),
                          "elapsed_s": round(sum(r.get("elapsed_s") or 0 for r in rows), 2),
                          "multiple_call_trials": [r["task_id"] for r in rows if r["n_tool_calls"] > 1],
                          "truncated_trials": [r["task_id"] for r in rows if r.get("finish_reason") == "length"]}
    pairs = Counter()
    for family, task in tasks:
        if family != "tables_read":
            pairs[str((done[("direct", task["id"])]["outcome"] == "correct",
                       done[("incise", task["id"])]["outcome"] == "correct"))] += 1
    analysis = {"finished_at": now(), "summaries": summaries, "paired_correctness": dict(pairs),
                "strict_incise_changed_outcomes": dict(Counter(
                    r["final_document_audit"]["outcome"] for r in done.values()
                    if r["arm"] == "incise" and r.get("final_document_audit") and r["final_document_audit"]["changed"]))}
    Path(str(BASE) + "_analysis.json").write_text(json.dumps(analysis, indent=2) + "\n")
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
