"""Frozen full-population Hermes qualification; no retries or prefix reuse."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.request
import urllib.error
import uuid
from types import SimpleNamespace

import hermes_full as host
import pi_composition as composition

ROOT = Path(__file__).resolve().parents[1]
from sensenova_hermes_qualify_audit_v1 import audit_row, verify_pins, runtime_snapshot
host.ROUTED_TABLE_TASKS = host.ROUTED_TABLE_TASKS | {"get-whole-table"}
BRIDGE = {"tool_search", "tool_describe", "tool_call"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["cpu", "live"])
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    stage = args.stage
    plan_path = args.plan.resolve()
    plan = json.loads(plan_path.read_text())
    verify_pins(plan)
    runtime_snapshot(plan)
    if stage == "live":
        cpu = json.loads((ROOT / plan["results"]["cpu"] / "summary.json").read_text())
        assert cpu["completed"] == len(plan["cpu_tasks"]) and all(
            outcome == "correct" for outcome in cpu["outcomes"]) and cpu["wire_compatible"], "CPU dispatch and sampler must pass first"
    for file, digest in plan["source_sha256"].items():
        assert sha(ROOT / file) == digest, file
    assert sha(plan["binary"]) == plan["binary_sha256"]
    props = json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/props"))
    assert props == plan["runtime"]
    for file, digest in plan["host_sha256"].items():
        assert sha(file) == digest, file
    pool = ROOT / plan["results"][stage]
    assert not pool.exists(), "Never replace a probe pool"
    pool.mkdir()
    (pool / "plan.json").write_bytes(plan_path.read_bytes())
    calls = []

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            value = props if self.path.startswith("/props") else {
                "object": "list", "data": [{"id": plan["model"], "object": "model"}]}
            body = json.dumps(value).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            record = {"path": self.path, "payload": payload}
            if "messages" not in payload:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'{"error":"Not an Ollama endpoint"}')
                return
            record["request_index"] = len(calls)
            calls.append(record)
            with (pool / "provider.jsonl").open("a") as f:
                f.write(json.dumps(record) + "\n")
            if stage == "live":
                # Observe exact requests; never strip fields or synthesize completion.
                req = urllib.request.Request(plan["endpoint"] + "/chat/completions",
                    data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=plan["timeout_s"]) as response:
                        body = response.read()
                        content_type = response.headers.get("Content-Type", "application/json")
                except urllib.error.HTTPError as exc:
                    body = exc.read()
                    record["response"] = {"status": exc.code, "body": body.decode("utf-8", errors="replace")}
                    with (pool / "responses.jsonl").open("a") as f:
                        f.write(json.dumps(record) + "\n")
                    self.send_response(exc.code)
                    self.end_headers()
                    self.wfile.write(body)
                    return
            else:
                prior = any(m.get("role") == "tool" for m in payload.get("messages", []))
                tools = payload.get("tools", [])
                direct = [t["function"]["name"] for t in tools if t["function"]["name"] not in BRIDGE]
                invocation = None
                for message in reversed(payload.get("messages", [])):
                    text = message.get("content")
                    if isinstance(text, str) and text.startswith("Incise resolved this request. Hermes exposes"):
                        invocation = json.loads(text.split("exactly ", 1)[1].split(". The host", 1)[0])
                        break
                if not prior and invocation is not None:
                    message = {"role": "assistant", "content": None, "tool_calls": [{
                        "id": "cpu-" + uuid.uuid4().hex, "type": "function",
                        "function": {"name": "tool_call", "arguments": json.dumps(invocation)}}]}
                    reason = "tool_calls"
                elif not prior and len(direct) == 1:
                    message = {"role": "assistant", "content": None, "tool_calls": [{
                        "id": "cpu-" + uuid.uuid4().hex, "type": "function",
                        "function": {"name": direct[0], "arguments": "{}"}}]}
                    reason = "tool_calls"
                else:
                    message = {"role": "assistant", "content": "Scripted completion."}
                    reason = "stop"
                envelope = {"id": "cpu", "object": "chat.completion", "created": 0,
                    "model": plan["model"], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
                if payload.get("stream"):
                    delta = dict(message)
                    if "tool_calls" in delta:
                        delta["tool_calls"] = [{**t, "index": i} for i, t in enumerate(delta["tool_calls"])]
                    chunks = [{**envelope, "object": "chat.completion.chunk", "choices": [
                        {"index": 0, "delta": delta, "finish_reason": None}]},
                        {**envelope, "object": "chat.completion.chunk", "choices": [
                        {"index": 0, "delta": {}, "finish_reason": reason}]}]
                    body = ("".join("data: " + json.dumps(c) + "\n\n" for c in chunks)
                        + "data: [DONE]\n\n").encode()
                    content_type = "text/event-stream"
                else:
                    body = json.dumps({**envelope, "choices": [{"index": 0, "message": message,
                        "finish_reason": reason}]}).encode()
                    content_type = "application/json"
            record["response"] = {"status": 200, "content_type": content_type, "body": body.decode("utf-8")}
            with (pool / "responses.jsonl").open("a") as f:
                f.write(json.dumps(record) + "\n")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    workspace = Path("/private/tmp/incise-sensenova-hermes-" + uuid.uuid4().hex)
    home = workspace / "home"
    home.mkdir(parents=True, mode=0o700)
    (home / "plugins").mkdir()
    (home / "plugins/incise").symlink_to(ROOT / "plugins/hermes", target_is_directory=True)
    endpoint = f"http://127.0.0.1:{server.server_port}/v1"
    config = {
        "model": {"default": plan["model"], "provider": "sensenova-local", "base_url": endpoint,
            "api_key": "local-probe"},
        "providers": {"sensenova-local": {"base_url": endpoint, "api_key": "local-probe",
            "default_model": plan["model"], "transport": "chat_completions", "extra_body": plan["sampling"]}},
        "plugins": {"enabled": ["incise"], "auto_update_check_hours": 0},
        "agent": {"context_length": 131072, "reasoning_effort": None},
        "model_overrides": {"custom": {plan["model"]: {
            "context_window": 131072, "supports_tools": True, "supports_reasoning": False}}},
        "auxiliary": {"title_generation": {"enabled": False}}, "auth": {"adopt_external_logins": False}}
    (home / "config.yaml").write_text(json.dumps(config, indent=2) + "\n")
    launcher = workspace / "hermes-probe"
    launcher.write_text(f"#!{plan['hermes_python']}\nfrom hermes_cli.main import main\nmain()\n")
    launcher.chmod(0o700)
    tasks = host.load_tasks()
    rows = []
    try:
        for task_id in plan["cpu_tasks" if stage == "cpu" else "live_tasks"]:
            task = tasks[task_id]
            sandbox = host.reset_sandbox(workspace / ("files-" + task_id), task)
            before = host.read_text(ROOT / task["fixture"])
            verify_pins(plan)
            runtime_before = runtime_snapshot(plan)
            initial_tree = {str(p.relative_to(sandbox)): sha(p) for p in sandbox.rglob("*") if p.is_file()}
            trace = workspace / (task_id + "-trace.jsonl")
            environment = {**os.environ, "HERMES_HOME": str(home), "HERMES_DISABLE_LAZY_INSTALLS": "1",
                "INCISE_BIN": plan["binary"], "INCISE_PROFILE": "safe-routed",
                "INCISE_HERMES_SEED": str(plan["seed"]), "INCISE_HERMES_MAX_TOKENS": "4096",
                "INCISE_HERMES_PARALLEL_TOOL_CALLS": "false", "INCISE_HERMES_TRACE": str(trace)}
            environment.pop("INCISE_MODEL_FAMILY", None)
            start = len(calls)
            started = time.monotonic()
            try:
                process = subprocess.run([str(launcher), "chat", "--query-file", "-", "--oneshot",
                "--format", "stream-json", "--model", plan["model"], "--provider", "sensenova-local",
                "--toolsets", "incise", "--max-turns", "6", "--run-budget", "360",
                "--in", str(sandbox), "--ignore-rules", "--source", "tool"],
                input=composition.prompt_for(task, before), text=True, capture_output=True,
                env=environment, timeout=plan["timeout_s"])
            except subprocess.TimeoutExpired as exc:
                decode = lambda value: value.decode("utf-8", errors="replace") if isinstance(value, bytes) else (value or "")
                process = SimpleNamespace(stdout=decode(exc.stdout), stderr=decode(exc.stderr) + "\nController timeout; no retry.", returncode=124)
            events = host.parse_json_lines(process.stdout)
            tool_calls, results, terminal = host.normalized_events(events)
            after = host.read_text(sandbox / task["fixture"])
            check = json.loads(subprocess.check_output(
                [plan["binary"], "check", str(sandbox / task["fixture"]), "--json"], text=True))
            raw = {"task_id": task_id, "elapsed_s": round(time.monotonic() - started, 3),
                "events": events, "tool_calls": tool_calls, "tool_results": results,
                "final_content": terminal.get("text", ""), "error": terminal.get("error"),
                "exit_code": process.returncode, "stderr": process.stderr, "stdout": process.stdout,
                "provider_requests": calls[start:], "initial_sha256": hashlib.sha256(before.encode()).hexdigest(),
                "final_sha256": hashlib.sha256(after.encode()).hexdigest(), "final_document": after,
                "trace": host.parse_json_lines(trace.read_text()) if trace.exists() else []}
            outcome, detail = host.grade_row(task, raw, before, after)
            raw["sandbox"] = str(sandbox.resolve())
            raw["initial_tree"] = initial_tree
            raw["final_tree"] = {str(p.relative_to(sandbox)): sha(p) for p in sandbox.rglob("*") if p.is_file()}
            raw["runtime_before"] = runtime_before
            try:
                raw["runtime_after"] = runtime_snapshot(plan)
            except Exception as exc:
                raw["runtime_error"] = repr(exc)
            row = {"raw": raw, "outcome": outcome, "detail": detail, "check": check}
            try:
                row["operational_audit"] = audit_row(plan, row, stage)
            except Exception as exc:
                row["operational_fault"] = repr(exc)
            rows.append(row)
            with (pool / "raw.jsonl").open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(task_id, outcome, process.returncode, "requests", len(calls) - start, flush=True)
            unresolved = sum(r["outcome"] != "correct" for r in rows)
            if row.get("operational_fault") or process.returncode or unresolved > 1 or (outcome != "correct" and raw["initial_sha256"] != raw["final_sha256"]):
                break
        wire_compatible = bool(calls) and all(
            q["payload"].get("model") == plan["model"]
            and "reasoning_effort" not in q["payload"]
            and q["payload"].get("chat_template_kwargs", {}).get("enable_thinking") is False
            and all(q["payload"].get(k) == v for k, v in plan["sampling"].items())
            and q["payload"].get("max_tokens") == 4096
            and q["payload"].get("parallel_tool_calls") is False
            for q in calls)
        summary = {"wire_compatible": wire_compatible, "stage": stage, "model_requests": len(calls) if stage == "live" else 0,
            "completed": len(rows), "outcomes": [r["outcome"] for r in rows],
            "scope": "Full-population qualification candidate. Mechanical/transport report only; separately sealed factual review required. No retries or prefix reuse.",
            "operational_faults": [r.get("operational_fault") for r in rows if r.get("operational_fault")],
            "source_unchanged": all(sha(ROOT / f) == h for f, h in plan["source_sha256"].items())}
        (pool / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
