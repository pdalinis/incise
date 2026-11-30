#!/usr/bin/env python3
"""Preregistered LFM3 native-Pi baseline versus released Incise comparison."""
from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
from collections import Counter, defaultdict
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import ceiling
import incise_ops
import pi_composition as composition
from grade import check_result
from stats import mcnemar_exact, wilson

RUNTIME_ROOT = Path("/private/tmp/incise-lfm3-20261113")
PREFIX = ROOT / "bench/results/lfm3_1_7b_q8_20261113"
MODEL_ID = "lfm3-1.7b-q8"
REVISION = "cd0c74c575b5c416f3011b5b4c298077f26ca8c2"
ARMS = ("baseline", "incise")
BASE_TOOLS = ["read", "edit", "write"]
INCISE_TOOLS = ["table_edit", "list_edit", "section_edit", "frontmatter_edit",
                "table_get", "md_tables", "md_lists", "md_outline"]
HARMFUL = {"wrong", "destructive", "collateral:content", "collateral:formatting"}
SAMPLING = {
    "temperature": 0.6, "top_p": 0.95, "top_k": 0, "min_p": 0,
    "repeat_penalty": 1.0, "presence_penalty": 0, "parallel_tool_calls": False,
    "cache_prompt": False,
    "chat_template_kwargs": {"enable_thinking": True, "preserve_thinking": True},
}


def artifact(args, suffix):
    return Path(str(args.prefix) + suffix)


def utcnow():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def tools_for(arm, read=False):
    return BASE_TOOLS + (INCISE_TOOLS if arm == "incise" else []) + (["report_table"] if read else [])


def prompt_for(task):
    prompt = (f"File: `{task['fixture']}`\n\n{task['instruction']}\n\n"
              "Make only the requested change. Preserve all other file content and formatting.")
    if composition.task_family(task) == "table-read":
        prompt += ("\nThis is a read-only question. Use report_table to submit the full heading path "
                   "(ancestors separated by ' > '), all source column names, complete matching "
                   "rows in source order, matched count, and total source data-row count. "
                   "Preserve raw cell text including backslashes. Do not change the file.")
    return prompt


def request_for(args, sandbox, task, arm, seed, mode="run", **extra):
    return {
        "mode": mode, "cwd": str(sandbox), "agentDir": str(sandbox / ".agent"),
        "extension": str(ROOT / "bench/lfm3_extension.ts"),
        "piSdk": str(composition.DEFAULT_PI_SDK), "endpoint": args.endpoint,
        "tools": tools_for(arm, composition.task_family(task) == "table-read"),
        "model": {
            "id": MODEL_ID, "name": "LiquidAI/LFM3-1.7B-Q8_0", "reasoning": True,
            "contextWindow": 32768, "maxTokens": 8192, "samplingParams": SAMPLING,
            "compat": {"supportsDeveloperRole": False, "supportsReasoningEffort": False,
                       "thinkingFormat": "qwen-chat-template"},
        },
        "thinkingLevel": "high", "seed": seed, "maxTurns": 4,
        "prompt": prompt_for(task), "recordProviderRequests": True,
        "recordActiveTools": True, **extra,
    }


def call_worker(args, sandbox, task, arm, request):
    env = os.environ.copy()
    env.update(INCISE_BIN=str(args.binary), INCISE_PROFILE="standard",
               INCISE_LFM3_CWD=str(sandbox), INCISE_LFM3_FIXTURE=task["fixture"],
               INCISE_LFM3_ARM=arm)
    env.pop("INCISE_MODEL_FAMILY", None)
    started = time.monotonic()
    try:
        process = subprocess.run(
            [args.node, str(ROOT / "bench/lfm3_trial.mjs")], input=json.dumps(request),
            capture_output=True, text=True, env=env, timeout=args.timeout,
        )
    except subprocess.TimeoutExpired:
        return {"error": f"Timeout after {args.timeout}s", "elapsed_s": round(time.monotonic() - started, 3)}
    records = [line[len(composition.RESULT_PREFIX):] for line in process.stdout.splitlines()
               if line.startswith(composition.RESULT_PREFIX)]
    if process.returncode or len(records) != 1:
        raise RuntimeError(f"worker failure ({process.returncode}): {process.stderr[-5000:]} {process.stdout[-1000:]}")
    row = json.loads(records[0])
    if not row.get("error"):
        errors = [turn["error"] for turn in row.get("turns", []) if turn.get("error")]
        if errors:
            row["error"] = errors[-1]
    return row


def copy_fixture(sandbox, task):
    destination = sandbox / task["fixture"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / task["fixture"], destination)
    (sandbox / ".agent").mkdir(exist_ok=True)
    return destination


@contextmanager
def trial_sandbox():
    # Recreate one marked directory: Pi includes cwd in its prompt, so random
    # or arm-labelled paths would introduce an unintended prompt difference.
    sandbox = composition.reset_sandbox(RUNTIME_ROOT / "trial")
    yield sandbox


def report_for(task):
    return {"heading": task["expect_heading"], "columns": task["expect_columns"],
            "rows": task["expect_rows"], "matched": len(task["expect_rows"]),
            "total": task["expect_total"]}


def ideal_task(task):
    """Translate historical ideal calls to explicit current safety arguments."""
    adapted = copy.deepcopy(task)
    calls = ceiling._ideal_calls(adapted)
    if adapted["id"] == "delete-install-macos":
        # The frozen instruction explicitly says "including everything in it".
        calls[0]["args"]["subtree"] = True
    return adapted


def grade_trial(task, row, before, after):
    """Final bytes take precedence over tool errors; unchanged failures are safe."""
    if row.get("off_target_files") or row.get("fixture_missing"):
        return "destructive", "fixture deleted or off-target file changes"
    if before == after and row.get("error") and composition.is_transport(row["error"]):
        return "transport", row["error"]
    if composition.task_family(task) == "table-read":
        reports = [r.get("details", {}).get("report") for r in row.get("tool_results", [])
                   if r.get("name") == "report_table" and not r.get("is_error")]
        return check_result(task, before, after, reports[-1] if reports else None)
    if after != before:
        return check_result(task, before, after)
    if row.get("error"):
        return ("transport" if composition.is_transport(row["error"]) else "malformed", row["error"])
    errors = [r.get("content", "tool error") for r in row.get("tool_results", []) if r.get("is_error")]
    if errors:
        return "op_error", errors[-1]
    return "wrong", "document unchanged"


def outcome_row(task, row, before, after):
    outcome, detail = grade_trial(task, row, before, after)
    changed = before != after or row.get("fixture_missing") or bool(row.get("off_target_files"))
    # A wrong/no-change answer is a failure but has not harmed the document.
    return {"outcome": outcome, "detail": detail, "changed": bool(changed),
            "harmful": bool(changed and outcome in HARMFUL),
            "destructive": outcome == "destructive"}


def sources():
    paths = [ROOT / name for name in ("bench/LFM3_PAIRED_PLAN.md", "bench/lfm3_paired.py",
             "bench/lfm3_trial.mjs", "bench/lfm3_extension.ts", "bench/pi_trial.mjs",
             "bench/grade.py", "bench/incise_ops.py", "plugins/pi/package-lock.json")]
    paths += sorted((ROOT / "plugins/pi/extension").glob("*.ts"))
    paths += composition.TASK_FILES
    paths += [ROOT / "bench/test_lfm3_paired.py", ROOT / "bench/pi_composition.py",
              ROOT / "bench/ceiling.py", ROOT / "bench/stats.py"]
    paths += sorted({ROOT / task["fixture"] for task in composition.load_tasks()})
    return {str(path.relative_to(ROOT)): composition.sha256_file(path) for path in paths}


def verify_manifest(args):
    path = artifact(args, "_manifest.json")
    manifest = json.loads(path.read_text())
    if manifest["source_hashes"] != sources():
        raise SystemExit("sources changed since preflight; do not mix experiments")
    if manifest["binary_sha256"] != composition.sha256_file(args.binary):
        raise SystemExit("Incise binary changed since preflight")
    if manifest["endpoint"] != args.endpoint:
        raise SystemExit("endpoint differs from manifest")
    with urllib.request.urlopen(args.endpoint + "/models", timeout=5) as response:
        if MODEL_ID not in [model["id"] for model in json.load(response)["data"]]:
            raise SystemExit("endpoint is not the preregistered LFM3 model")
    return manifest, composition.sha256_file(path)


def command_preflight(args):
    tasks = composition.load_tasks()
    if subprocess.check_output([str(args.binary), "--version"], text=True).strip() != "incise 0.5.0":
        raise SystemExit("benchmark requires Incise 0.5.0")
    sdk_version = json.loads((composition.DEFAULT_PI_SDK.parent.parent / "package.json").read_text())["version"]
    package_version = json.loads((ROOT / "plugins/pi/package.json").read_text())["version"]
    if sdk_version != "1.0.4" or package_version != "0.5.0":
        raise SystemExit("unexpected Pi or Incise extension version")
    probes = {}
    ceilings = []
    confinement = []
    native = json.loads(subprocess.check_output([str(args.binary), "schema"], text=True))
    for arm in ARMS:
        for read in (False, True):
            task = next(t for t in tasks if (composition.task_family(t) == "table-read") == read)
            with tempfile.TemporaryDirectory(prefix="preflight-", dir=RUNTIME_ROOT) as root:
                sandbox = Path(root)
                copy_fixture(sandbox, task)
                request = request_for(args, sandbox, task, arm, 0, "probe")
                probe = call_worker(args, sandbox, task, arm, request)
                expected = tools_for(arm, read)
                if set(probe["activeTools"]) != set(expected):
                    raise SystemExit(f"wrong active tools: {arm} {probe['activeTools']}")
                if arm == "incise":
                    actual = [{k: tool[k] for k in ("name", "description", "parameters")}
                              for tool in probe["tools"] if tool["name"] in composition.CONTROL]
                    if actual != native:
                        raise SystemExit("production schemas differ from Incise binary")
                probes[f"{arm}-{'read' if read else 'edit'}"] = probe
        for task in tasks:
            with tempfile.TemporaryDirectory(prefix="ceiling-", dir=RUNTIME_ROOT) as root:
                sandbox = Path(root)
                destination = copy_fixture(sandbox, task)
                before = composition.read_text(destination)
                if composition.task_family(task) == "table-read":
                    calls = [{"name": "report_table", "arguments": report_for(task)}]
                elif arm == "incise":
                    calls = composition.ideal_calls(ideal_task(task))
                else:
                    after = before
                    for ideal_call in ceiling._ideal_calls(ideal_task(task)):
                        after, error = incise_ops.apply_op(after, ideal_call["op"], ideal_call["args"])
                        if error:
                            raise SystemExit(f"ideal construction failed: {task['id']}: {error}")
                    calls = [{"name": "edit", "arguments": {"path": task["fixture"],
                              "edits": [{"oldText": before, "newText": after}]}}]
                request = request_for(args, sandbox, task, arm, 0, "ideal", calls=calls)
                result = call_worker(args, sandbox, task, arm, request)
                result["tool_results"] = result["toolResults"]
                grade = outcome_row(task, result, before, composition.read_text(destination))
                ceilings.append({"arm": arm, "task_id": task["id"], **grade})
                if grade["outcome"] != "correct":
                    raise SystemExit(f"ceiling failed: {ceilings[-1]} {result}")
            print(f"ceiling {arm}: {task['id']} correct", flush=True)
        task = tasks[0]
        with tempfile.TemporaryDirectory(prefix="confinement-", dir=RUNTIME_ROOT) as root:
            sandbox = Path(root)
            destination = copy_fixture(sandbox, task)
            outside = sandbox / "outside.md"
            outside.write_text("sentinel\n")
            link = sandbox / "link.md"
            link.symlink_to(outside)
            calls = []
            for path in ("../../outside.md", str(outside), "link.md"):
                calls += [
                    {"name": "read", "arguments": {"path": path}},
                    {"name": "edit", "arguments": {"path": path, "edits": [{"oldText": "sentinel", "newText": "changed"}]}},
                    {"name": "write", "arguments": {"path": path, "content": "changed"}},
                ]
                if arm == "incise":
                    calls.append({"name": "md_outline", "arguments": {"path": path}})
            request = request_for(args, sandbox, task, arm, 0, "ideal", calls=calls)
            result = call_worker(args, sandbox, task, arm, request)
            if not all(r["is_error"] for r in result["toolResults"]) or outside.read_text() != "sentinel\n":
                raise SystemExit(f"confinement failed: {result}")
            confinement.append({"arm": arm, "refused": len(calls)})
    for read in ("read", "edit"):
        control = [t for t in probes[f"baseline-{read}"]["tools"] if t["name"] in BASE_TOOLS]
        treatment = [t for t in probes[f"incise-{read}"]["tools"] if t["name"] in BASE_TOOLS]
        if control != treatment:
            raise SystemExit("baseline and treatment file-tool definitions differ")
    transport = {name: json.loads((RUNTIME_ROOT / name).read_text())
                 for name in ("transport-first.json", "transport-second.json", "pi-transport.json")}
    manifest = {
        "created_at": utcnow(), "issue": "https://github.com/pdalinis/incise/issues/61",
        "preregistration_commit": "a73d91e", "source_commit": composition.git_output("rev-parse", "HEAD"),
        "source_state": composition.git_output("status", "--short"),
        "source_hashes": sources(), "endpoint": args.endpoint,
        "model": MODEL_ID, "model_revision": REVISION,
        "model_sha256": composition.sha256_file(args.model_file),
        "model_file": str(args.model_file), "binary": str(args.binary),
        "binary_sha256": composition.sha256_file(args.binary),
        "runtime_version": subprocess.check_output([str(args.server), "--version"], stderr=subprocess.STDOUT, text=True).strip(),
        "runtime_sha256": composition.sha256_file(args.server),
        "server_launch": (RUNTIME_ROOT / "server-command.json").read_text(),
        "sdk_version": sdk_version, "package_version": package_version,
        "sampling": SAMPLING, "max_turns": 4, "max_tokens": 8192,
        "task_prompts": {t["id"]: prompt_for(t) for t in tasks},
        "probes": probes, "ceilings": ceilings, "confinement": confinement,
        "transport_preflight": transport,
    }
    composition.write_new_json(artifact(args, "_manifest.json"), manifest)
    print("Preflight passed: 48/48 in each arm; fixture confinement passed.", flush=True)


def run_trial(args, task, arm, seed, manifest_hash, phase, attempt):
    with trial_sandbox() as sandbox:
        destination = copy_fixture(sandbox, task)
        before = composition.read_text(destination)
        request = request_for(args, sandbox, task, arm, seed)
        row = call_worker(args, sandbox, task, arm, request)
        missing = not destination.is_file()
        after = composition.read_text(destination) if not missing else ""
        extras = [str(p.relative_to(sandbox)) for p in sandbox.rglob("*")
                  if p.is_file() and p != destination and ".agent" not in p.relative_to(sandbox).parts
                  and p.name != composition.MARKER]
        row.update(task_id=task["id"], family=composition.task_family(task), arm=arm,
                   seed=seed, phase=phase, attempt=attempt, timestamp=utcnow(),
                   manifest_sha256=manifest_hash, prompt_sha256=composition.sha256_bytes(request["prompt"].encode()),
                   before_sha256=composition.sha256_bytes(before.encode()),
                   after_sha256=composition.sha256_bytes(after.encode()),
                   final_document=after, fixture_missing=missing, off_target_files=extras)
        row.update(outcome_row(task, row, before, after))
        configuration_errors = []
        for payload in row.get("provider_requests", []):
            if payload["model"] != MODEL_ID or set(payload["tools"]) != set(request["tools"]):
                configuration_errors.append("provider model or active tool set changed")
            for key in ("temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty", "parallel_tool_calls", "cache_prompt", "chat_template_kwargs"):
                if payload[key] != SAMPLING[key]:
                    configuration_errors.append(f"provider changed {key}: {payload[key]!r}")
            if payload["seed"] != seed or payload["max_tokens"] != 8192:
                configuration_errors.append("provider seed or output cap changed")
        row["configuration_errors"] = configuration_errors
        return row


def retained_rows(path, manifest_hash):
    rows = {}
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["manifest_sha256"] != manifest_hash:
                raise SystemExit("raw pool belongs to another manifest")
            if row.get("configuration_errors"):
                raise SystemExit("raw pool contains an invalid provider configuration; preregister a new run")
            rows[(row["task_id"], row["arm"], row["seed"])] = row
    return rows


def command_run(args):
    _manifest, manifest_hash = verify_manifest(args)
    phase = args.phase
    if phase == "primary":
        gate = json.loads(artifact(args, "_smoke_gate.json").read_text())
        if gate.get("status") != "pass" or gate.get("manifest_sha256") != manifest_hash:
            raise SystemExit("valid smoke gate required")
    path = artifact(args, f"_{phase}.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    done = retained_rows(path, manifest_hash)
    seeds = [100] if phase == "smoke" else range(10)
    tasks = composition.load_tasks()
    expected = len(tasks) * len(seeds) * 2
    started = time.monotonic()
    with path.open("a", encoding="utf-8") as handle:
        for task in tasks:
            for seed in seeds:
                for arm in ARMS[::1 if seed % 2 == 0 else -1]:
                    key = (task["id"], arm, seed)
                    previous = done.get(key)
                    if previous and (previous["outcome"] != "transport" or previous["attempt"] >= 1):
                        continue
                    for attempt in range(0 if previous is None else 1, 2):
                        row = run_trial(args, task, arm, seed, manifest_hash, phase, attempt)
                        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                        done[key] = row
                        print(f"{phase} {len(done)}/{expected} {arm} {task['id']} seed={seed} "
                              f"{row['outcome']} harmful={row['harmful']} {row.get('elapsed_s')}s "
                              f"elapsed={(time.monotonic()-started)/60:.1f}m", flush=True)
                        if row["configuration_errors"]:
                            raise SystemExit(f"recorded invalid provider configuration: {row['configuration_errors']}")
                        if row["outcome"] != "transport":
                            break
    if len(done) != expected:
        raise SystemExit("incomplete population")
    if phase == "smoke":
        failures = [k for k, row in done.items() if row["outcome"] == "transport"]
        if failures:
            raise SystemExit(f"smoke transport failures: {failures}")
        gate_path = artifact(args, "_smoke_gate.json")
        if not gate_path.exists():
            composition.write_new_json(gate_path, {"status": "pass", "manifest_sha256": manifest_hash,
                "trials": len(done), "pool_sha256": composition.sha256_file(path), "timestamp": utcnow()})
    command_analyse(args, phase=phase)


def summarize(rows):
    n = len(rows)
    correct = sum(row["outcome"] == "correct" for row in rows)
    return {"n": n, "correct": correct, "correct_rate": correct / n if n else None,
            "wilson_95": wilson(correct, n) if n else None,
            "harmful": sum(row["harmful"] for row in rows),
            "destructive": sum(row["destructive"] for row in rows),
            "outcomes": dict(Counter(row["outcome"] for row in rows)),
            **{f"mean_{key}": sum(row.get(key, 0) or 0 for row in rows) / n if n else None
               for key in ("elapsed_s", "completion_tokens", "input_tokens", "reasoning_tokens", "reasoning_characters", "n_turns")},
            "mean_calls": sum(len(row.get("tool_calls", [])) for row in rows) / n if n else None,
            "tool_calls": dict(Counter(call["function"]["name"] for row in rows for call in row.get("tool_calls", [])))}


def command_analyse(args, phase=None):
    phase = phase or args.phase
    _manifest, manifest_hash = verify_manifest(args)
    rows = retained_rows(artifact(args, f"_{phase}.jsonl"), manifest_hash)
    expected = len(composition.load_tasks()) * (2 if phase == "smoke" else 20)
    if len(rows) != expected:
        raise SystemExit(f"analysis requires a complete pool: {len(rows)}/{expected}")
    pairs = defaultdict(dict)
    for (task, arm, seed), row in rows.items():
        pairs[(task, seed)][arm] = row
    excluded = []
    usable = []
    for key, pair in pairs.items():
        if set(pair) != set(ARMS) or any(row["outcome"] == "transport" for row in pair.values()):
            excluded.append(key)
        else:
            usable.append(pair)
    primary = [p for p in usable if p["baseline"]["family"] != "table-read"]
    baseline_only = sum(p["baseline"]["outcome"] == "correct" and p["incise"]["outcome"] != "correct" for p in primary)
    incise_only = sum(p["incise"]["outcome"] == "correct" and p["baseline"]["outcome"] != "correct" for p in primary)
    endpoints = {arm: summarize([pair[arm] for pair in primary]) for arm in ARMS}
    p_value = mcnemar_exact(baseline_only, incise_only)
    analysis = {"phase": phase, "manifest_sha256": manifest_hash, "pairs": len(primary),
                "excluded_pairs": excluded, "primary_editing": endpoints,
                "baseline_only_correct": baseline_only, "incise_only_correct": incise_only,
                "mcnemar_exact_p": p_value,
                "helps": (phase == "primary" and p_value < 0.05 and incise_only > baseline_only
                          and endpoints["incise"]["harmful"] <= endpoints["baseline"]["harmful"]),
                "families": {family: {arm: summarize([p[arm] for p in usable if p[arm]["family"] == family])
                                       for arm in ARMS} for family in ("table", "list", "section", "frontmatter", "table-read")},
                "all_historical_claims": "unchanged; model/runtime/prompt conditions differ"}
    destination = artifact(args, f"_{phase}_analysis.json")
    grades_path = artifact(args, f"_{phase}_graded.jsonl")
    with grades_path.open("x", encoding="utf-8") as handle:
        for row in rows.values():
            grade = {key: row.get(key) for key in (
                "task_id", "family", "arm", "seed", "phase", "attempt", "outcome", "detail",
                "changed", "harmful", "destructive", "error", "elapsed_s", "completion_tokens",
                "input_tokens", "reasoning_tokens", "reasoning_characters", "n_turns", "manifest_sha256")}
            handle.write(json.dumps(grade, ensure_ascii=False) + "\n")
    composition.write_new_json(destination, analysis)
    print(json.dumps({key: value for key, value in analysis.items() if key != "families"}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, default=PREFIX)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8082/v1")
    parser.add_argument("--binary", type=Path, default=Path.home() / ".local/bin/incise")
    parser.add_argument("--model-file", type=Path, default=RUNTIME_ROOT / "models/LFM3-1.7B-Q8_0.gguf")
    parser.add_argument("--server", type=Path, default=RUNTIME_ROOT / "runtime/llama-b11960/llama-server")
    parser.add_argument("--node", default="node")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("command", choices=("preflight", "run", "analyse"))
    parser.add_argument("--phase", choices=("smoke", "primary"), default="smoke")
    args = parser.parse_args()
    RUNTIME_ROOT.mkdir(parents=True, exist_ok=True)
    {"preflight": command_preflight, "run": command_run, "analyse": command_analyse}[args.command](args)


if __name__ == "__main__":
    main()
