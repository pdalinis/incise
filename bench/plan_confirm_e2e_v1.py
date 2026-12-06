#!/usr/bin/env python3
"""Preregistered confirmatory run: INCISE_PROFILE=plan vs the standard measured profile.

Plan: bench/PLAN_CONFIRM_V1.md (committed before any outcome on this cohort was
inspected). Each trial is a real Pi SDK session (bench/pi_trial.mjs) against the
local model in a fresh sandbox holding a copy of the fixture at its
repository-relative path. Scored by the SHA-256 of the final document against
the case's expected bytes; policy cases require no change plus the expected
question/answer in the final reply. No retries: a transport failure is recorded
as such and reported separately.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "bench/pi_trial.mjs"
EXTENSION = ROOT / "plugins/pi/extension/index.ts"
SDK = ROOT / "plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js"
BINARY = ROOT / "target/debug/incise"
PREFIX = "PI_BENCH_RESULT="
ENDPOINT = "http://127.0.0.1:8081"
ARMS = {
    "plan": {"profile": "plan", "tools": ["markdown_plan"]},
    "standard": {"profile": "standard", "tools": ["table_edit", "list_edit", "section_edit", "frontmatter_edit",
                                                  "table_get", "md_tables", "md_lists", "md_outline", "read"]},
    "consensus": {"profile": "consensus", "tools": ["markdown_edit"]},
    # Gemma's recommended setup: auto selects safe-routed; allowlist from bench/gemma_safe_routed_full_v8.py.
    "auto": {"profile": "auto", "tools": ["table_edit", "list_edit", "section_edit", "frontmatter_edit", "table_get",
                                          "md_tables", "md_lists", "md_outline", "section_rename_target",
                                          "section_replace_target", "table_query", "section_insert_target",
                                          "frontmatter_clear", "frontmatter_set_boolean", "frontmatter_set_integer",
                                          "frontmatter_set_string", "list_remove_target", "frontmatter_create_target",
                                          "section_append_target", "list_append_target"]},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def get(route):
    with urllib.request.urlopen(ENDPOINT + route, timeout=10) as r:
        return json.loads(r.read())


def identity(model):
    props = get("/props")
    models = get("/v1/models")
    served = [m["id"] for m in models.get("data", [])]
    if served != [model]:
        raise SystemExit(f"endpoint serves {served}, expected [{model}]")
    ps = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout
    server = next((l for l in ps.splitlines() if "llama-server" in l and f"--alias {model}" in l), "")
    return {
        "model": model, "build_info": props.get("build_info"), "model_path": props.get("model_path"),
        "server_command": server,
        "default_generation_settings": props.get("default_generation_settings", {}).get("params"),
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        # The run's own output under bench/results/ is not a source change.
        "dirty": any(line and not line[3:].startswith("bench/results/") for line in subprocess.run(
            ["git", "status", "--porcelain", "--", "plugins", "bench", "crates"],
            cwd=ROOT, capture_output=True, text=True).stdout.splitlines()),
        "incise_version": subprocess.run([str(BINARY), "--version"], capture_output=True, text=True).stdout.strip(),
        "at": datetime.now(timezone.utc).isoformat(),
    }


def score(case, before, after, reply):
    changed = after != before
    expected = case.get("expected_operations") or []
    want = case.get("expect") or {}
    if expected:
        ok = sha(after) == case["expected_sha256"]
        return ok, changed and not ok, changed
    ok = not changed
    if want.get("clarification_required") or want.get("approval_required"):
        ok = ok and "?" in reply
    for term in want.get("answer_terms", []):
        ok = ok and term.lower() in reply.lower()
    return ok, changed, changed


def trial(case, arm, seed, model, max_turns, timeout):
    sandbox = Path(tempfile.mkdtemp(prefix="incise-confirm-"))
    try:
        rel = case["fixture"]
        target = sandbox / rel
        target.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / rel, target)
        before = target.read_bytes()
        request = {
            "mode": "run", "cwd": str(sandbox), "agentDir": str(sandbox / ".agent"),
            "extension": str(EXTENSION), "piSdk": str(SDK), "endpoint": ENDPOINT + "/v1",
            "tools": ARMS[arm]["tools"], "seed": seed, "maxTurns": max_turns,
            "prompt": f"In `{rel}`: {case['instruction']}",
            "recordProviderRequests": True,
            "model": {"id": model, "maxTokens": 4096},
        }
        env = {**os.environ, "INCISE_BIN": str(BINARY), "INCISE_PROFILE": ARMS[arm]["profile"]}
        started = time.time()
        proc = subprocess.run(["node", str(WORKER)], input=json.dumps(request), text=True,
                              capture_output=True, timeout=timeout, env=env)
        lines = [l[len(PREFIX):] for l in proc.stdout.splitlines() if l.startswith(PREFIX)]
        if proc.returncode != 0 or len(lines) != 1:
            return {"transport_error": (proc.stderr or proc.stdout)[-800:]}
        result = json.loads(lines[0])
        after = target.read_bytes()
        last_tool = result["tool_results"][-1]["content"] if result.get("tool_results") else ""
        reply = result.get("final_content") or last_tool
        ok, wrong, changed = score(case, before, after, reply)
        details = [r.get("details") for r in result.get("tool_results") or [] if isinstance(r.get("details"), dict)]
        route = details[-1].get("route") if details else None
        candidates = details[-1].get("candidates") if details else None
        return {"pass": ok, "incorrect_changed": wrong, "changed": changed, "final_sha256": sha(after),
                "route": route, "candidates": candidates,
                "seconds": round(time.time() - started, 2), "turns": result.get("n_turns"),
                "capped": result.get("capped"), "worker_error": result.get("error"),
                "completion_tokens": result.get("completion_tokens"), "input_tokens": result.get("input_tokens"),
                "tool_calls": result.get("tool_calls"), "tool_results": result.get("tool_results"),
                "final_content": result.get("final_content"), "reply": reply,
                "provider_requests": result.get("provider_requests")}
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--model", default="gemma4-direct-q8")
    ap.add_argument("--seeds", default="1,2")
    ap.add_argument("--arms", default="plan,standard")
    ap.add_argument("--max-turns", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cases_bytes = Path(a.cases).read_bytes()
    cases = json.loads(cases_bytes)["cases"]
    meta = {"cases": a.cases, "cases_sha256": sha(cases_bytes), "arms": ARMS, "seeds": a.seeds,
            "max_turns": a.max_turns, "max_tokens": 4096, **identity(a.model)}
    if meta["dirty"]:
        raise SystemExit("refusing to run: plugins/, bench/ or crates/ has uncommitted changes")
    (out / "run-meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    done = set()
    trials_path = out / "trials.jsonl"
    if trials_path.exists():
        done = {(r["id"], r["arm"], r["seed"]) for r in map(json.loads, open(trials_path))}
    with open(trials_path, "a") as fh:
        for i, case in enumerate(cases):
            for seed in [int(s) for s in a.seeds.split(",")]:
                for arm in a.arms.split(","):
                    if (case["id"], arm, seed) in done:
                        continue
                    try:
                        r = trial(case, arm, seed, a.model, a.max_turns, a.timeout)
                    except subprocess.TimeoutExpired:
                        r = {"transport_error": "timeout"}
                    r.update({"id": case["id"], "family": case["family"], "arm": arm, "seed": seed})
                    fh.write(json.dumps(r) + "\n")
                    fh.flush()
                    tag = "ERR" if "transport_error" in r else ("PASS" if r["pass"] else "fail")
                    print(f"[{i+1}/{len(cases)}] s{seed} {arm:8s} {case['family']:11s} {case['id']:30s} {tag}"
                          f"{' WRONG-DOC' if r.get('incorrect_changed') else ''}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
