"""Confirm the candidate through the real CLI without a recording provider proxy."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

import hermes_full as host
import pi_composition as composition

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "bench/sensenova_loop_9b_q8_hermes_direct_v1_20261130_plan.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    plan = json.loads(PLAN.read_text())
    for file, digest in {**plan["source_sha256"], **plan["host_sha256"], **plan["fixture_sha256"]}.items():
        assert sha(ROOT / file) == digest, file
    assert sha(plan["binary"]) == plan["binary_sha256"]
    assert json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/props")) == plan["runtime"]
    pool = ROOT / plan["result"]
    assert not pool.exists()
    pool.mkdir()
    (pool / "plan.json").write_bytes(PLAN.read_bytes())
    work = Path(tempfile.mkdtemp(prefix="incise-hermes-direct-"))
    home = work / "home"
    (home / "plugins").mkdir(parents=True)
    (home / "plugins/incise").symlink_to(ROOT / "plugins/hermes", target_is_directory=True)
    (home / "config.yaml").write_bytes((ROOT / plan["configuration"]).read_bytes())
    launcher = work / "hermes-direct"
    launcher.write_text(f"#!{plan['hermes_python']}\nfrom hermes_cli.main import main\nmain()\n")
    launcher.chmod(0o700)
    task = host.load_tasks()[plan["task"]]
    sandbox = host.reset_sandbox(work / "files", task)
    before = host.read_text(ROOT / task["fixture"])
    trace = work / "trace.jsonl"
    env = {**os.environ, "HERMES_HOME": str(home), "INCISE_BIN": plan["binary"],
        "INCISE_PROFILE": "safe-routed", "INCISE_HERMES_SEED": str(plan["seed"]),
        "INCISE_HERMES_MAX_TOKENS": "4096", "INCISE_HERMES_PARALLEL_TOOL_CALLS": "false",
        "INCISE_HERMES_TRACE": str(trace), "HERMES_DISABLE_LAZY_INSTALLS": "1"}
    env.pop("INCISE_MODEL_FAMILY", None)
    start = time.monotonic()
    process = subprocess.run([str(launcher), "chat", "--query-file", "-", "--oneshot",
        "--format", "stream-json", "--model", plan["model"], "--provider", "sensenova-local",
        "--toolsets", "incise", "--max-turns", "6", "--run-budget", "360",
        "--in", str(sandbox), "--ignore-rules", "--source", "tool"],
        input=composition.prompt_for(task, before), text=True, capture_output=True, env=env, timeout=420)
    events = host.parse_json_lines(process.stdout)
    calls, results, terminal = host.normalized_events(events)
    after = host.read_text(sandbox / task["fixture"])
    raw = {"task_id": task["id"], "stdout": process.stdout, "stderr": process.stderr,
        "events": events, "tool_calls": calls, "tool_results": results,
        "final_content": terminal.get("text", ""), "error": terminal.get("error"),
        "exit_code": process.returncode, "elapsed_s": round(time.monotonic() - start, 3),
        "trace": host.parse_json_lines(trace.read_text()) if trace.exists() else [],
        "initial_sha256": hashlib.sha256(before.encode()).hexdigest(),
        "final_sha256": hashlib.sha256(after.encode()).hexdigest(), "final_document": after}
    check = json.loads(subprocess.check_output([plan["binary"], "check", str(sandbox / task["fixture"]), "--json"]))
    outcome, detail = host.grade_row(task, raw, before, after)
    (pool / "raw.json").write_text(json.dumps({"raw": raw, "outcome": outcome, "detail": detail,
        "check": check}, indent=2) + "\n")
    print(outcome, process.returncode, raw["final_content"])


if __name__ == "__main__":
    main()
