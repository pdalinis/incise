#!/usr/bin/env python3
"""Fresh paired control for three vendor-recommended LFM3 sampling settings."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request

import lfm3_diagnostic as diagnostic

ROOT = diagnostic.ROOT
PREFIX = ROOT / "bench/results/lfm3_sampling_control_v1_20261114"
WORK = diagnostic.original.RUNTIME_ROOT / "sampling-control"
PREREGISTRATION = "d996f1e"
SEED = 303
CONDITIONS = ("original", "recommended")


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def settings(condition):
    result = copy.deepcopy(diagnostic.original.SAMPLING)
    result["repeat_last_n"] = 64
    if condition == "recommended":
        result.update(temperature=0.1, top_k=50, repeat_penalty=1.1)
    elif condition != "original":
        raise ValueError(condition)
    return result


@contextmanager
def sampling_condition(condition):
    # Dependency injection into the already validated collector; no file or
    # model-facing prompt/schema changes and no concurrent sessions here.
    saved = diagnostic.original.SAMPLING
    diagnostic.original.SAMPLING = settings(condition)
    try:
        yield
    finally:
        diagnostic.original.SAMPLING = saved


def canonical(value):
    return json.loads(json.dumps(value))


def build_parser_config(args):
    with urllib.request.urlopen(args.endpoint.removesuffix("/v1") + "/props", timeout=10) as response:
        props = json.load(response)
    schemas = {}
    for profile in ("standard", "safe-small"):
        command = [str(args.binary), "schema"] + ([] if profile == "standard" else ["--profile", profile])
        candidates = json.loads(subprocess.check_output(command, text=True))
        name = "frontmatter_edit" if profile == "standard" else "frontmatter_set"
        schemas[profile] = next(t for t in candidates if t["name"] == name)
    cases = [
        ("empty-string", "", {"type": "string"}),
        ("null", None, {"type": "null"}),
        ("true", True, {"type": "boolean"}),
        ("false", False, {"type": "boolean"}),
        ("integer", 7, {"type": "integer"}),
        ("decimal", 1.25, {"type": "number"}),
        ("date-string", "2026-09-12", {"type": "string"}),
        ("literal-quotes", '""', {"type": "string"}),
        ("marker-string", "* second star item", {"type": "string"}),
        ("selector-object", {"Owner": "dana"}, {"type": "object", "properties": {"Owner": {"type": "string"}}, "required": ["Owner"]}),
    ]
    config = {"chat_template": props["chat_template"], "bos_token": props["bos_token"],
              "eos_token": props["eos_token"], "schemas": schemas,
              "cases": [{"name": name, "value": value, "schema": schema} for name, value, schema in cases]}
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / "parser-config.json"
    path.write_text(json.dumps(config, indent=2) + "\n")
    return path, config


def command_parser(args):
    path, config = build_parser_config(args)
    process = subprocess.run([str(args.parser_probe), str(path)], capture_output=True, text=True, check=True)
    cases = json.loads(process.stdout)
    result = {
        "scope": "CPU-only canonical template/parser round trips, not generated model choices",
        "preregistration": PREREGISTRATION, "cases": cases,
        "typed_pass": all(c["pass"] for c in cases if c["mode"] == "typed"),
        "counts": {mode: {"pass": sum(c["pass"] for c in cases if c["mode"] == mode),
                          "n": sum(c["mode"] == mode for c in cases)} for mode in ("typed", "standard", "safe-small")},
        "template_sha256": hashlib.sha256(config["chat_template"].encode()).hexdigest(),
        "config_sha256": diagnostic.original.composition.sha256_file(path),
        "probe_binary_sha256": diagnostic.original.composition.sha256_file(args.parser_probe),
        "probe_source_sha256": diagnostic.original.composition.sha256_file(ROOT / "bench/lfm3_parser_probe.cpp"),
        "runtime_source_archive_sha256": diagnostic.original.composition.sha256_file(WORK / "llama-b11960.tar.gz"),
        "stderr": process.stderr,
    }
    diagnostic.original.composition.write_new_json(artifact(args, "_parser.json"), result)
    print(json.dumps({"typed_pass": result["typed_pass"], "counts": result["counts"],
                      "failed": [c for c in cases if not c["pass"]]}, indent=2), flush=True)


def source_hashes():
    result = diagnostic.source_hashes()
    for name in ("bench/LFM3_SAMPLING_CONTROL_V1_PLAN.md", "bench/lfm3_sampling_control.py",
                 "bench/lfm3_parser_probe.cpp", "bench/test_lfm3_sampling_control.py"):
        result[name] = diagnostic.original.composition.sha256_file(ROOT / name)
    return result


def command_preflight(args):
    parser_path = artifact(args, "_parser.json")
    parser = json.loads(parser_path.read_text())
    if not parser["typed_pass"]:
        raise RuntimeError("typed parser round-trip failure; no scored inference is authorized by this protocol")
    ordering_path = artifact(args, "_parser_required_first.json")
    ordering = json.loads(ordering_path.read_text())
    if any(v["pass"] != v["n"] for v in ordering["counts"].values()):
        raise RuntimeError("required-first parser diagnostic failed; investigate before sampling")
    old, props = diagnostic.verify_runtime(args)
    if props["default_generation_settings"]["params"]["repeat_last_n"] != 64:
        raise RuntimeError("unexpected server repetition window")
    previous = json.loads((ROOT / "bench/results/lfm3_diagnostic_v1_20261113_manifest.json").read_text())
    ceilings = []
    probe = None
    task = diagnostic.load_tasks()[0]
    with tempfile.TemporaryDirectory(prefix="sampling-probe-", dir=diagnostic.original.RUNTIME_ROOT) as root:
        sandbox = Path(root)
        diagnostic.original.copy_fixture(sandbox, task)
        request = diagnostic.worker_request(args, sandbox, task, "standard", SEED, "probe")
        probe = diagnostic.invoke(args, sandbox, task, "standard", request)
        if probe.get("error") or probe["tools"] != previous["probes"]["standard"]["tools"]:
            raise RuntimeError("standard tool schemas or prompt metadata changed")
        with sampling_condition("original"):
            control = diagnostic.worker_request(args, sandbox, task, "standard", SEED)
        with sampling_condition("recommended"):
            treatment = diagnostic.worker_request(args, sandbox, task, "standard", SEED)
        left, right = copy.deepcopy(control), copy.deepcopy(treatment)
        for value in (left, right):
            for key in ("temperature", "top_k", "repeat_penalty"):
                del value["model"]["samplingParams"][key]
        if left != right:
            raise RuntimeError("constructed requests differ beyond the three preregistered knobs")
    for task in diagnostic.load_tasks():
        with tempfile.TemporaryDirectory(prefix="sampling-ceiling-", dir=diagnostic.original.RUNTIME_ROOT) as root:
            sandbox = Path(root)
            destination = diagnostic.original.copy_fixture(sandbox, task)
            before = diagnostic.original.composition.read_text(destination)
            request = diagnostic.worker_request(args, sandbox, task, "standard", SEED, "ideal",
                calls=diagnostic.original.composition.ideal_calls(task))
            row = diagnostic.invoke(args, sandbox, task, "standard", request)
            row["tool_results"] = row.get("toolResults", [])
            grade = diagnostic.original.outcome_row(task, row, before, diagnostic.original.composition.read_text(destination))
            if grade["outcome"] != "correct":
                raise RuntimeError(f"ceiling failed: {task['id']} {grade}")
            ceilings.append({"task_id": task["id"], **grade})
            print("ceiling", task["id"], "correct", flush=True)
    with urllib.request.urlopen("https://huggingface.co/api/models/LiquidAI/LFM3-1.7B", timeout=30) as response:
        revision = json.load(response)["sha"]
    url = f"https://huggingface.co/LiquidAI/LFM3-1.7B/raw/{revision}/README.md"
    readme = urllib.request.urlopen(url, timeout=30).read()
    excerpt = next(line for line in readme.decode().splitlines()
                   if "General" in line and "tool use" in line and "temperature" in line)
    if not all(token in excerpt for token in ("temperature=0.1", "top_k=50", "repetition_penalty=1.1")):
        raise RuntimeError("current model-card sampling values changed; preregister again")
    manifest = {
        "created_at": diagnostic.original.utcnow(), "preregistration_commit": PREREGISTRATION,
        "source_commit": diagnostic.original.composition.git_output("rev-parse", "HEAD"),
        "source_hashes": source_hashes(), "settings": {c: settings(c) for c in CONDITIONS},
        "tasks": list(diagnostic.TASK_IDS), "seed": SEED, "sessions": 16,
        "endpoint": args.endpoint, "timeout": args.timeout, "max_turns": 8,
        "model_sha256": old["model_sha256"], "binary_sha256": old["binary_sha256"],
        "runtime_sha256": old["runtime_sha256"], "server_props": props,
        "parser_sha256": diagnostic.original.composition.sha256_file(parser_path),
        "parser_ordering_sha256": diagnostic.original.composition.sha256_file(ordering_path),
        "parser_limitation": "Standard optional-before-required ordering is not recognized; all tested scalar round trips pass in required-first order. Runtime unchanged in both arms; no attribution of earlier failures to this issue.",
        "vendor_source": {"url": url, "revision": revision, "readme_sha256": hashlib.sha256(readme).hexdigest(),
                          "sampling_excerpt": excerpt},
        "probe": probe, "ceilings": ceilings,
        "prompts": {t["id"]: diagnostic.original.prompt_for(t) for t in diagnostic.load_tasks()},
        "command": ["python3", "bench/lfm3_sampling_control.py", "run"],
    }
    diagnostic.original.composition.write_new_json(artifact(args, "_manifest.json"), manifest)
    print("Preflight passed; paired requests differ only in three sampling knobs.", flush=True)


def summarize(rows, complete):
    cells = {}
    for scoring in ("strict", "audit"):
        cells[scoring] = {}
        for condition in CONDITIONS:
            checkpoints = [r["checkpoints"]["8"] for r in rows.values() if r["condition"] == condition]
            n = len(checkpoints)
            cells[scoring][condition] = {
                "n": n, "correct": sum(c[scoring]["outcome"] == "correct" for c in checkpoints),
                "harmful": sum(c[scoring]["harmful"] for c in checkpoints),
                "mean_elapsed_s": sum(c["elapsed_s"] for c in checkpoints) / n if n else None,
                "mean_output_tokens": sum(c["completion_tokens"] for c in checkpoints) / n if n else None,
                "mean_requests": sum(c["actual_requests"] for c in checkpoints) / n if n else None,
                "argument_flags": [f for c in checkpoints for f in c["argument_flags"]],
            }
    def scores(condition, scoring):
        return {r["task_id"]: r["checkpoints"]["8"][scoring]["outcome"] == "correct"
                for r in rows.values() if r["condition"] == condition}
    return canonical({
        "status": "complete" if complete else "provisional", "sessions": len(rows), "expected_sessions": 16,
        "updated_at": diagnostic.original.utcnow(), "cells": cells,
        "paired": {s: diagnostic.comparison(scores("original", s), scores("recommended", s)) for s in ("strict", "audit")},
        "outcomes": [{"task_id": r["task_id"], "condition": r["condition"], "execution": r["execution_status"],
                      "strict": r["checkpoints"]["8"]["strict"], "audit": r["checkpoints"]["8"]["audit"]} for r in rows.values()],
        "interpretation": "Eight failure-selected tasks, one seed; three-knob bundle; no overall-accuracy or individual-knob claim.",
    })


def progress(args, rows):
    path = artifact(args, "_progress.json")
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(summarize(rows, False), indent=2) + "\n")
    os.replace(temp, path)


def first_payload(row):
    path = ROOT / row["trace_dir"] / "request-0001.json"
    return json.loads(path.read_text()) if path.exists() else None


def compare_pair(left, right):
    left, right = copy.deepcopy(left), copy.deepcopy(right)
    for payload in (left, right):
        if payload is not None:
            for key in ("temperature", "top_k", "repeat_penalty"):
                payload.pop(key, None)
    return left == right


def command_run(args):
    manifest_path = artifact(args, "_manifest.json")
    manifest = json.loads(manifest_path.read_text())
    if source_hashes() != manifest["source_hashes"] or args.timeout != manifest["timeout"] or args.endpoint != manifest["endpoint"]:
        raise RuntimeError("source or arguments differ from manifest")
    diagnostic.verify_runtime(args)
    mh = diagnostic.original.composition.sha256_file(manifest_path)
    rows = {}
    path = artifact(args, "_sessions.jsonl")
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["manifest_sha256"] != mh or row["configuration_errors"]:
                raise RuntimeError("existing pool is invalid or from another manifest")
            rows[(row["task_id"], row["condition"])] = row
    with path.open("a", encoding="utf-8") as handle:
        for index, task in enumerate(diagnostic.load_tasks()):
            for condition in CONDITIONS[::1 if index % 2 == 0 else -1]:
                key = (task["id"], condition)
                previous = rows.get(key)
                if previous and (not previous["retryable_transport"] or previous["attempt"] == 1):
                    continue
                for attempt in range(0 if previous is None else 1, 2):
                    local = copy.copy(args)
                    local.prefix = Path(str(args.prefix) + "_" + condition)
                    with sampling_condition(condition):
                        row = diagnostic.run_session(local, task, "standard", SEED, attempt, mh)
                    row["condition"] = condition
                    other = rows.get((task["id"], CONDITIONS[1] if condition == CONDITIONS[0] else CONDITIONS[0]))
                    if other and not compare_pair(first_payload(row), first_payload(other)):
                        row["configuration_errors"].append("paired first requests differ beyond three settings")
                    handle.write(json.dumps(row) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                    rows[key] = row
                    progress(args, rows)
                    print(f"sampling {len(rows)}/16 {condition} {task['id']} "
                          f"strict={row['checkpoints']['8']['strict']['outcome']} "
                          f"audit={row['checkpoints']['8']['audit']['outcome']} "
                          f"requests={row['actual_requests']} status={row['execution_status']}", flush=True)
                    if row["configuration_errors"] or row["execution_status"] == "worker_failure":
                        raise RuntimeError(f"recorded configuration/instrumentation failure: {row['configuration_errors']}")
                    if not row["retryable_transport"]:
                        break
    if len(rows) != 16:
        raise RuntimeError("incomplete population")
    analysis = summarize(rows, True)
    analysis["manifest_sha256"] = mh
    diagnostic.original.composition.write_new_json(artifact(args, "_analysis.json"), analysis)
    with artifact(args, "_graded.jsonl").open("x") as handle:
        for row in rows.values():
            checkpoint = row["checkpoints"]["8"]
            handle.write(json.dumps({"task_id": row["task_id"], "condition": row["condition"],
                                    **{k: v for k, v in checkpoint.items() if k != "final_document"}}) + "\n")
    artifact(args, "_progress.json").write_text(json.dumps(analysis, indent=2) + "\n")
    print("Sampling control complete: 16 sessions, eight fresh pairs.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("parser", "preflight", "run"))
    parser.add_argument("--prefix", type=Path, default=PREFIX)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8082/v1")
    parser.add_argument("--binary", type=Path, default=Path.home() / ".local/bin/incise")
    parser.add_argument("--model-file", type=Path, default=diagnostic.original.RUNTIME_ROOT / "models/LFM3-1.7B-Q8_0.gguf")
    parser.add_argument("--server", type=Path, default=diagnostic.original.RUNTIME_ROOT / "runtime/llama-b11960/llama-server")
    parser.add_argument("--parser-probe", type=Path, default=WORK / "parser-build/incise-parser-probe")
    parser.add_argument("--node", default="node")
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    args.prefix.parent.mkdir(parents=True, exist_ok=True)
    {"parser": command_parser, "preflight": command_preflight, "run": command_run}[args.command](args)


if __name__ == "__main__":
    main()
