#!/usr/bin/env python3
"""Targeted LFM3 profile comparison with shared four/eight-turn checkpoints."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import copy
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import lfm3_paired as original
from stats import mcnemar_exact

PREFIX = ROOT / "bench/results/lfm3_diagnostic_v1_20261113"
PLAN = ROOT / "bench/LFM3_DIAGNOSTIC_V1_PLAN.md"
PREREGISTRATION = "560d31f"
TASK_IDS = (
    "add-row-aligned-repad", "add-item-paren-delimiter", "add-item-mixed-markers",
    "insert-release-at-top", "insert-troubleshooting", "insert-subsection-last",
    "clear-title", "release-bump",
)
PROFILES = ("standard", "safe-small")
SEEDS = (201, 202)
OLD_POOL = ROOT / "bench/results/lfm3_1_7b_q8_20261113_smoke.jsonl"
OLD_MANIFEST = ROOT / "bench/results/lfm3_1_7b_q8_20261113_manifest.json"
NARROW_TOOLS = (
    "md_tables", "table_get", "table_add_row", "table_update_cell", "md_lists",
    "list_get", "list_add_item", "md_outline", "section_insert", "section_append",
    "frontmatter_get", "frontmatter_set",
)


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def load_tasks():
    tasks = {t["id"]: t for t in original.composition.load_tasks()}
    return [tasks[tid] for tid in TASK_IDS]


def tools_for(profile):
    return original.BASE_TOOLS + list(original.INCISE_TOOLS if profile == "standard" else NARROW_TOOLS)


def frontmatter_without_keys(document, keys):
    """Return untouched bytes plus exact allowed scalar spellings; no YAML rewrite."""
    lines = document.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None
    closing = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip("\r\n") == "---"), None)
    if closing is None:
        return None
    values = {}
    kept = []
    for index, line in enumerate(lines):
        match = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*):[ \t]*(.*?)(?:\r?\n)?", line)
        if 0 < index < closing and match and match[1] in keys:
            if match[1] in values:
                return None
            values[match[1]] = match[2]
        else:
            kept.append(line)
    return "".join(kept), values


def audit_grade(task, row, before, after):
    strict = original.outcome_row(task, row, before, after)
    if strict["outcome"] == "correct" or row.get("fixture_missing") or row.get("off_target_files"):
        return {**strict, "audit_rule": None}
    accepted = False
    rule = None
    if task["id"] in ("clear-title", "release-bump"):
        keys = {"title"} if task["id"] == "clear-title" else {"version", "released"}
        old = frontmatter_without_keys(before, keys)
        new = frontmatter_without_keys(after, keys)
        if old is not None and new is not None and old[0] == new[0]:
            if task["id"] == "clear-title":
                accepted = new[1] in ({"title": value} for value in ("", "null", '""', "''"))
                rule = "blank-title-spelling"
            else:
                def spellings(value):
                    return {value, f'"{value}"', f"'{value}'"}
                accepted = (set(new[1]) == keys and new[1]["version"] in spellings("0.5.0")
                            and new[1]["released"] in spellings("2026-09-12"))
                rule = "release-scalar-spelling-and-new-key-position"
    elif task["id"] == "insert-nested-ratelimits":
        for position in ("first-child", "last-child"):
            expected = before
            calls = copy.deepcopy(original.ceiling._ideal_calls(task))
            calls[0]["args"]["position"] = position
            for call in calls:
                expected, error = original.incise_ops.apply_op(expected, call["op"], call["args"])
                if error:
                    raise RuntimeError(error)
            if after == expected:
                accepted = True
                rule = "exact-first-or-last-api-child"
                break
    if accepted:
        return {"outcome": "correct", "detail": f"supplemental audit: {rule}",
                "changed": before != after, "harmful": False, "destructive": False,
                "audit_rule": rule}
    return {**strict, "audit_rule": None}


def command_audit(args):
    tasks = {t["id"]: t for t in original.composition.load_tasks()}
    retained = {}
    for line in OLD_POOL.read_text().splitlines():
        row = json.loads(line)
        retained[(row["task_id"], row["arm"], row["seed"])] = row
    records = []
    for row in retained.values():
        task = tasks[row["task_id"]]
        before = original.composition.read_text(ROOT / task["fixture"])
        audit = audit_grade(task, row, before, row["final_document"])
        records.append({"task_id": task["id"], "arm": row["arm"], "seed": row["seed"],
                        "original_outcome": row["outcome"], "audit": audit})
    changed = [r for r in records if r["original_outcome"] != r["audit"]["outcome"]]
    result = {"old_pool_sha256": original.composition.sha256_file(OLD_POOL),
              "preregistration": PREREGISTRATION, "records": records, "changed": changed,
              "interpretation": "Supplemental fixed-rule audit only; original outcomes remain unchanged."}
    original.composition.write_new_json(artifact(args, "_audit.json"), result)
    print(json.dumps({"changed": changed}, indent=2), flush=True)


def narrow_ideal(task):
    calls = []
    for raw in original.ceiling._ideal_calls(task):
        args = copy.deepcopy(raw["args"])
        args["path"] = task["fixture"]
        if raw["op"] == "section-insert":
            parent = args.pop("section")
            if isinstance(parent, str):
                parent = {"heading": parent}
            elif "path" in parent:
                parent = {("heading" if key == "path" else key): value for key, value in parent.items()}
            args["parent"] = parent
            args["new_heading"] = args.pop("heading")
            name = "section_insert"
        else:
            name = raw["op"].replace("-", "_")
        if name not in NARROW_TOOLS:
            raise RuntimeError(f"unsupported narrow ceiling: {name}")
        calls.append({"name": name, "arguments": args})
    return calls


def worker_request(args, sandbox, task, profile, seed, mode="run", **extra):
    request = original.request_for(args, sandbox, task, "incise", seed, mode, **extra)
    request.update(tools=tools_for(profile), maxTurns=8)
    return request


def worker_environment(args, sandbox, task, profile):
    env = os.environ.copy()
    env.update(INCISE_BIN=str(args.binary), INCISE_PROFILE=profile,
               INCISE_LFM3_CWD=str(sandbox), INCISE_LFM3_FIXTURE=task["fixture"],
               INCISE_LFM3_ARM="incise")
    env.pop("INCISE_MODEL_FAMILY", None)
    return env


def invoke(args, sandbox, task, profile, request, diagnostic=False):
    worker = ROOT / ("bench/lfm3_diagnostic_trial.mjs" if diagnostic else "bench/lfm3_trial.mjs")
    started = time.monotonic()
    process = subprocess.Popen([args.node, str(worker)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, start_new_session=True,
                               env=worker_environment(args, sandbox, task, profile))
    timeout = False
    try:
        stdout, stderr = process.communicate(json.dumps(request), timeout=args.timeout)
    except subprocess.TimeoutExpired:
        timeout = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            stdout, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
    if timeout:
        return {"error": f"generation wall timeout after {args.timeout}s", "wall_timeout": True,
                "elapsed_s": time.monotonic() - started, "stdout": stdout, "stderr": stderr}
    records = [line[len(original.composition.RESULT_PREFIX):] for line in stdout.splitlines()
               if line.startswith(original.composition.RESULT_PREFIX)]
    if process.returncode or len(records) != 1:
        return {"error": f"worker exited {process.returncode}: {stderr[-5000:]}",
                "worker_failure": True, "stdout": stdout, "stderr": stderr,
                "elapsed_s": time.monotonic() - started}
    return json.loads(records[0])


def source_hashes():
    result = original.sources()
    for name in ("bench/LFM3_DIAGNOSTIC_V1_PLAN.md", "bench/lfm3_diagnostic.py",
                 "bench/lfm3_diagnostic_trial.mjs", "bench/test_lfm3_diagnostic.py",
                 "bench/test_lfm3_diagnostic_trial.mjs"):
        result[name] = original.composition.sha256_file(ROOT / name)
    return result


def verify_runtime(args):
    old = json.loads(OLD_MANIFEST.read_text())
    for path, expected in ((args.binary, old["binary_sha256"]),
                           (args.model_file, old["model_sha256"]),
                           (args.server, old["runtime_sha256"])):
        if original.composition.sha256_file(path) != expected:
            raise RuntimeError(f"runtime artifact changed: {path}")
    with urllib.request.urlopen(args.endpoint + "/models", timeout=5) as response:
        if [r["id"] for r in json.load(response)["data"]] != [original.MODEL_ID]:
            raise RuntimeError("wrong model endpoint")
    props_url = args.endpoint.removesuffix("/v1") + "/props"
    with urllib.request.urlopen(props_url, timeout=5) as response:
        props = json.load(response)
    if Path(props["model_path"]).resolve() != args.model_file.resolve():
        raise RuntimeError("server loaded another model file")
    return old, props


def command_preflight(args):
    old, props = verify_runtime(args)
    if not artifact(args, "_audit.json").exists():
        raise RuntimeError("run the fixed scoring audit first")
    probes = {}
    ceilings = []
    confinement = []
    for profile in PROFILES:
        task = load_tasks()[0]
        with tempfile.TemporaryDirectory(prefix="diag-probe-", dir=original.RUNTIME_ROOT) as root:
            sandbox = Path(root)
            original.copy_fixture(sandbox, task)
            request = worker_request(args, sandbox, task, profile, 201, "probe")
            result = invoke(args, sandbox, task, profile, request)
            if result.get("error") or set(result["activeTools"]) != set(tools_for(profile)):
                raise RuntimeError(f"probe failed: {result}")
            native_command = [str(args.binary), "schema"]
            if profile == "safe-small":
                native_command += ["--profile", profile]
            schemas = json.loads(subprocess.check_output(native_command, text=True))
            selected = {t["name"]: {k: t[k] for k in ("name", "description", "parameters")}
                        for t in result["tools"]}
            if any(selected[tool["name"]] != tool for tool in schemas):
                raise RuntimeError("selected profile schemas differ from binary")
            probes[profile] = result
            calls = [{"name": name, "arguments": {"path": "../../outside.md"}}
                     for name in ("read", "md_tables", "md_lists", "md_outline")]
            request = worker_request(args, sandbox, task, profile, 201, "ideal", calls=calls)
            refused = invoke(args, sandbox, task, profile, request)
            if not all(r["is_error"] for r in refused.get("toolResults", [])) or len(refused.get("toolResults", [])) != len(calls):
                raise RuntimeError("profile confinement failed")
            confinement.append({"profile": profile, "refused": len(calls)})
        for task in load_tasks():
            with tempfile.TemporaryDirectory(prefix="diag-ceiling-", dir=original.RUNTIME_ROOT) as root:
                sandbox = Path(root)
                destination = original.copy_fixture(sandbox, task)
                before = original.composition.read_text(destination)
                calls = (original.composition.ideal_calls(task) if profile == "standard" else narrow_ideal(task))
                request = worker_request(args, sandbox, task, profile, 201, "ideal", calls=calls)
                row = invoke(args, sandbox, task, profile, request)
                row["tool_results"] = row.get("toolResults", [])
                grade = original.outcome_row(task, row, before, original.composition.read_text(destination))
                if grade["outcome"] != "correct":
                    raise RuntimeError(f"ceiling failed: {profile} {task['id']} {grade} {row}")
                ceilings.append({"profile": profile, "task_id": task["id"], **grade})
                print("ceiling", profile, task["id"], "correct", flush=True)
    file_tools = lambda probe: [t for t in probe["tools"] if t["name"] in original.BASE_TOOLS]
    if file_tools(probes["standard"]) != file_tools(probes["safe-small"]):
        raise RuntimeError("native tools differ between profiles")
    sdk_version = json.loads((original.composition.DEFAULT_PI_SDK.parent.parent / "package.json").read_text())["version"]
    package_version = json.loads((ROOT / "plugins/pi/package.json").read_text())["version"]
    binary_version = subprocess.check_output([str(args.binary), "--version"], text=True).strip()
    if (sdk_version, package_version, binary_version) != ("1.0.4", "0.5.0", "incise 0.5.0"):
        raise RuntimeError("unexpected package versions")
    manifest = {"created_at": original.utcnow(), "preregistration_commit": PREREGISTRATION,
                "source_commit": original.composition.git_output("rev-parse", "HEAD"),
                "source_hashes": source_hashes(), "old_pool_sha256": original.composition.sha256_file(OLD_POOL),
                "audit_sha256": original.composition.sha256_file(artifact(args, "_audit.json")),
                "model": original.MODEL_ID, "model_sha256": old["model_sha256"],
                "binary_sha256": old["binary_sha256"], "runtime_sha256": old["runtime_sha256"],
                "model_revision": original.REVISION, "original_manifest": str(OLD_MANIFEST.relative_to(ROOT)),
                "endpoint": args.endpoint, "server_props": props, "probes": probes,
                "ceilings": ceilings, "confinement": confinement, "sampling": original.SAMPLING,
                "max_turns": 8, "checkpoints": [4, 8], "wall_seconds": args.timeout,
                "tasks": list(TASK_IDS), "seeds": list(SEEDS), "sessions": 32,
                "prompts": {t["id"]: original.prompt_for(t) for t in load_tasks()},
                "sdk_version": sdk_version, "package_version": package_version,
                "command": [sys.executable, "bench/lfm3_diagnostic.py", "run"]}
    original.composition.write_new_json(artifact(args, "_manifest.json"), manifest)
    print("Preflight passed: eight ideal tasks per profile; schemas and confinement match.", flush=True)


def normalize_messages(messages):
    row = {"tool_calls": [], "tool_results": [], "turns": [], "completion_tokens": 0,
           "input_tokens": 0, "reasoning_characters": 0}
    for message in messages:
        if message["role"] == "assistant":
            content = message.get("content", [])
            calls = [{"id": p["id"], "type": "function", "function": {
                "name": p["name"], "arguments": json.dumps(p.get("arguments", {}))}}
                for p in content if p["type"] == "toolCall"]
            usage = message.get("usage", {})
            thinking = "".join(p.get("thinking", "") for p in content if p["type"] == "thinking")
            row["tool_calls"] += calls
            row["completion_tokens"] += usage.get("output", 0)
            row["input_tokens"] += usage.get("input", 0)
            row["reasoning_characters"] += len(thinking)
            row["turns"].append({"tool_calls": calls, "finish_reason": message.get("stopReason"),
                                 "error": message.get("errorMessage"), "reasoning_content": thinking})
        elif message["role"] == "toolResult":
            row["tool_results"].append({"tool_call_id": message["toolCallId"], "name": message["toolName"],
                "is_error": bool(message.get("isError")), "details": message.get("details"),
                "content": "".join(p.get("text", "") for p in message.get("content", []) if p["type"] == "text")})
    return row


def read_traces(trace_dir):
    snapshots = [json.loads(path.read_text()) for path in sorted(trace_dir.glob("turn-*.json"))]
    requests = [json.loads(path.read_text()) for path in sorted(trace_dir.glob("request-*.json"))]
    return snapshots, requests


def endpoint(task, snapshot, before, budget, requests, execution):
    row = normalize_messages(snapshot.get("messages", []))
    row.update({k: snapshot[k] for k in ("final_document", "fixture_missing", "off_target_files", "elapsed_s")})
    strict = original.outcome_row(task, row, before, row["final_document"])
    audit = audit_grade(task, row, before, row["final_document"])
    completed = min(snapshot.get("completed_turn_events", 0), budget)
    actual_requests = min(len(requests), budget)
    argument_flags = []
    for index, call in enumerate(row["tool_calls"], 1):
        name = call["function"]["name"]
        params = json.loads(call["function"]["arguments"])
        if name in ("list_edit", "list_add_item") and re.match(r"^(?:[-+*]|\d+[.)])\s", str(params.get("text", ""))):
            argument_flags.append({"call": index, "flag": "list-text-includes-marker"})
        value = params.get("value")
        if name in ("frontmatter_edit", "frontmatter_set") and isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            argument_flags.append({"call": index, "flag": "value-includes-quote-wrapping"})
    return {"budget": budget, "strict": strict, "audit": audit,
            "elapsed_s": row["elapsed_s"], "actual_requests": actual_requests,
            "completed_turn_events": completed, "execution_status": execution,
            **{k: row[k] for k in ("completion_tokens", "input_tokens", "reasoning_characters")},
            "tools": [call["function"]["name"] for call in row["tool_calls"]],
            "refusals": [r for r in row["tool_results"] if r["is_error"]],
            "argument_flags": argument_flags,
            "mutation_turns": [index + 1 for index, turn in enumerate(row["turns"])
                if any(c["function"]["name"] in set(original.INCISE_TOOLS[:4]) |
                       {"edit", "write", "table_add_row", "table_update_cell", "list_add_item",
                        "section_insert", "section_append", "frontmatter_set"} for c in turn["tool_calls"])],
            "final_document": row["final_document"]}


def verify_requests(requests, task, profile, seed):
    errors = []
    if len(requests) > 8:
        errors.append(f"provider request cap exceeded: {len(requests)}")
    for payload in requests:
        if payload.get("model") != original.MODEL_ID or payload.get("seed") != seed or payload.get("max_tokens") != 8192:
            errors.append("model, seed, or output cap mismatch")
        names = [t["function"]["name"] for t in payload.get("tools", [])]
        if set(names) != set(tools_for(profile)):
            errors.append("active tool set mismatch")
        for key, expected in original.SAMPLING.items():
            if payload.get(key) != expected:
                errors.append(f"sampling mismatch: {key}")
        user = [m for m in payload.get("messages", []) if m["role"] == "user"]
        content = user[0].get("content") if len(user) == 1 else None
        if isinstance(content, list) and all(p.get("type") == "text" for p in content):
            content = "".join(p["text"] for p in content)
        if content != original.prompt_for(task):
            errors.append("user prompt changed")
    return errors


def run_session(args, task, profile, seed, attempt, manifest_hash):
    trace_dir = artifact(args, "_traces") / task["id"] / str(seed) / profile / str(attempt)
    trace_dir.mkdir(parents=True, exist_ok=False)
    with original.trial_sandbox() as sandbox:
        destination = original.copy_fixture(sandbox, task)
        before = original.composition.read_text(destination)
        request = worker_request(args, sandbox, task, profile, seed,
                                 fixture=str(destination), traceDir=str(trace_dir.resolve()))
        started = time.monotonic()
        result = invoke(args, sandbox, task, profile, request, diagnostic=True)
        snapshots, requests = read_traces(trace_dir)
        final = {"final_document": original.composition.read_text(destination) if destination.is_file() else "",
                 "fixture_missing": not destination.is_file(),
                 "off_target_files": [str(p.relative_to(sandbox)) for p in sandbox.rglob("*")
                    if not p.is_dir() and p != destination and ".agent" not in p.relative_to(sandbox).parts
                    and p.name != original.composition.MARKER],
                 "elapsed_s": result.get("elapsed_s", time.monotonic() - started),
                 "messages": snapshots[-1]["messages"] if snapshots else [],
                 "completed_turn_events": min(8, len(snapshots))}
        at_four = next((s for s in snapshots if s["completed_turn_events"] == 4), final)
        status = "wall_timeout" if result.get("wall_timeout") else "worker_failure" if result.get("worker_failure") else "completed"
        record = {"task_id": task["id"], "family": original.composition.task_family(task),
                  "profile": profile, "seed": seed, "attempt": attempt, "timestamp": original.utcnow(),
                  "manifest_sha256": manifest_hash, "trace_dir": str(trace_dir.relative_to(ROOT)),
                  "execution_status": status, "worker_result": result, "actual_requests": len(requests),
                  "checkpoints": {"4": endpoint(task, at_four, before, 4, requests, status),
                                  "8": endpoint(task, final, before, 8, requests, status)},
                  "configuration_errors": verify_requests(requests, task, profile, seed),
                  "snapshot_events": len(snapshots)}
        for budget, checkpoint in record["checkpoints"].items():
            previous_document = before
            changed_turns = []
            for snapshot in snapshots:
                turn = snapshot["completed_turn_events"]
                if turn > int(budget):
                    break
                if snapshot["final_document"] != previous_document:
                    changed_turns.append(turn)
                previous_document = snapshot["final_document"]
            checkpoint["document_change_turns"] = changed_turns
        if len(requests) >= 4 and len(snapshots) >= 4 and at_four is final:
            record["configuration_errors"].append("missing turn-four snapshot")
        valid_turns = [turn for turn in normalize_messages(final["messages"])["turns"]
                       if turn["finish_reason"] not in ("error", "aborted")]
        error_text = str(result.get("error", "")) + " ".join(str(t.get("error", "")) for t in normalize_messages(final["messages"])["turns"])
        record["retryable_transport"] = (not valid_turns and not result.get("wall_timeout")
            and any(token.lower() in error_text.lower() for token in ("ECONNREFUSED", "fetch failed", "APIConnection", "HTTP 500", "Connection refused")))
        return record


def load_records(args, manifest_hash):
    rows = {}
    path = artifact(args, "_sessions.jsonl")
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["manifest_sha256"] != manifest_hash or row.get("configuration_errors"):
                raise RuntimeError("pool has mismatched manifest or invalid configuration")
            rows[(row["task_id"], row["seed"], row["profile"])] = row
    return rows


def comparison(left, right):
    keys = sorted(set(left) & set(right))
    a = sum(left[k] and not right[k] for k in keys)
    b = sum(right[k] and not left[k] for k in keys)
    return {"pairs": len(keys), "left_only_correct": a, "right_only_correct": b,
            "mcnemar_exact_p_descriptive": mcnemar_exact(a, b)}


def analysis_for(rows, complete):
    cells = {}
    comparisons = {}
    for scoring in ("strict", "audit"):
        cells[scoring] = {}
        for profile in PROFILES:
            for budget in (4, 8):
                selected = [r for r in rows.values() if r["profile"] == profile]
                cps = [r["checkpoints"][str(budget)] for r in selected]
                cells[scoring][f"{profile}-{budget}"] = {
                    "n": len(cps), "correct": sum(c[scoring]["outcome"] == "correct" for c in cps),
                    "harmful": sum(c[scoring]["harmful"] for c in cps),
                    "outcomes": dict(Counter(c[scoring]["outcome"] for c in cps)),
                    "mean_actual_requests": sum(c["actual_requests"] for c in cps) / len(cps) if cps else None,
                    "mean_elapsed_s": sum(c["elapsed_s"] for c in cps) / len(cps) if cps else None,
                    "tool_calls": dict(Counter(tool for c in cps for tool in c["tools"])),
                    "trials_with_native_mutations": sum(bool(set(c["tools"]) & {"edit", "write"}) for c in cps),
                    "trials_without_mutations": sum(not c["mutation_turns"] for c in cps),
                    "trials_with_refusals": sum(bool(c["refusals"]) for c in cps),
                    "argument_flags": dict(Counter(flag["flag"] for c in cps for flag in c["argument_flags"])),
                    "first_mutation_turn": dict(Counter(c["mutation_turns"][0] if c["mutation_turns"] else "none" for c in cps))}
        def scores(profile, budget):
            return {(r["task_id"], r["seed"]): r["checkpoints"][str(budget)][scoring]["outcome"] == "correct"
                    for r in rows.values() if r["profile"] == profile}
        comparisons[scoring] = {
            "standard-4-vs-8": comparison(scores("standard", 4), scores("standard", 8)),
            "safe-small-4-vs-8": comparison(scores("safe-small", 4), scores("safe-small", 8)),
            "standard-vs-safe-small-at-4": comparison(scores("standard", 4), scores("safe-small", 4)),
            "standard-vs-safe-small-at-8": comparison(scores("standard", 8), scores("safe-small", 8))}
    late_changes = [{"task_id": r["task_id"], "seed": r["seed"], "profile": r["profile"],
                     "four": r["checkpoints"]["4"]["strict"], "eight": r["checkpoints"]["8"]["strict"],
                     "late_mutation_turns": [i for i in r["checkpoints"]["8"]["document_change_turns"] if i > 4]}
                    for r in rows.values() if r["checkpoints"]["4"]["final_document"] != r["checkpoints"]["8"]["final_document"]]
    return {"status": "complete" if complete else "provisional", "sessions": len(rows), "expected_sessions": 32,
            "updated_at": original.utcnow(), "cells": cells, "comparisons": comparisons,
            "execution_statuses": dict(Counter(r["execution_status"] for r in rows.values())),
            "late_document_changes": late_changes,
            "interpretation": "Selected failure tasks and two repeated seeds; dependent trajectory checkpoints; no general accuracy claim."}


def write_progress(args, rows):
    path = artifact(args, "_progress.json")
    # This file is explicitly mutable telemetry, not a historical result pool.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(analysis_for(rows, False), indent=2) + "\n")
    os.replace(temporary, path)


def command_run(args):
    manifest_path = artifact(args, "_manifest.json")
    manifest = json.loads(manifest_path.read_text())
    if manifest["source_hashes"] != source_hashes() or manifest["endpoint"] != args.endpoint or manifest["wall_seconds"] != args.timeout:
        raise RuntimeError("sources or runtime arguments changed since preflight")
    verify_runtime(args)
    manifest_hash = original.composition.sha256_file(manifest_path)
    rows = load_records(args, manifest_hash)
    path = artifact(args, "_sessions.jsonl")
    with path.open("a", encoding="utf-8") as handle:
        for task in load_tasks():
            for seed in SEEDS:
                for profile in PROFILES[::1 if seed % 2 == 0 else -1]:
                    key = (task["id"], seed, profile)
                    previous = rows.get(key)
                    if previous and (not previous["retryable_transport"] or previous["attempt"] == 1):
                        continue
                    for attempt in range(0 if previous is None else 1, 2):
                        record = run_session(args, task, profile, seed, attempt, manifest_hash)
                        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                        rows[key] = record
                        write_progress(args, rows)
                        print(f"diagnostic {len(rows)}/32 {profile} {task['id']} seed={seed} "
                              f"4={record['checkpoints']['4']['strict']['outcome']} "
                              f"8={record['checkpoints']['8']['strict']['outcome']} "
                              f"requests={record['actual_requests']} status={record['execution_status']}", flush=True)
                        if record["configuration_errors"] or record["execution_status"] == "worker_failure":
                            raise RuntimeError(f"recorded instrumentation/configuration failure: {record.get('configuration_errors')} {record['worker_result'].get('error')}")
                        if not record["retryable_transport"]:
                            break
    if len(rows) != 32:
        raise RuntimeError("incomplete diagnostic population")
    original.composition.write_new_json(artifact(args, "_analysis.json"), analysis_for(rows, True))
    with artifact(args, "_graded.jsonl").open("x") as handle:
        for row in rows.values():
            for budget, checkpoint in row["checkpoints"].items():
                grade = {"task_id": row["task_id"], "seed": row["seed"], "profile": row["profile"],
                         **{k: v for k, v in checkpoint.items() if k != "final_document"}}
                handle.write(json.dumps(grade) + "\n")
    print("Diagnostic complete: 32 sessions, 64 checkpoints; final analysis saved.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "preflight", "run"))
    parser.add_argument("--prefix", type=Path, default=PREFIX)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8082/v1")
    parser.add_argument("--binary", type=Path, default=Path.home() / ".local/bin/incise")
    parser.add_argument("--model-file", type=Path, default=original.RUNTIME_ROOT / "models/LFM3-1.7B-Q8_0.gguf")
    parser.add_argument("--server", type=Path, default=original.RUNTIME_ROOT / "runtime/llama-b11960/llama-server")
    parser.add_argument("--node", default="node")
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    args.prefix.parent.mkdir(parents=True, exist_ok=True)
    {"audit": command_audit, "preflight": command_preflight, "run": command_run}[args.command](args)


if __name__ == "__main__":
    main()
