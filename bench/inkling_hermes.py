#!/usr/bin/env python3
"""Qualify Inkling through the installed Hermes CLI with an isolated home."""
import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import urllib.request
import uuid

import hermes_full as host
import pi_composition as pi

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_hermes_v1_20261129"
BASE = ROOT / "bench/results" / NAME
PLAN_PATH = ROOT / "bench" / f"{NAME}_plan.json"
PROFILE = "inkling-auto"
HOME = Path(f"/private/tmp/{NAME}_home")
SANDBOX = Path(f"/private/tmp/{NAME}_sandbox")
CAPTURE = []
FALLBACK_CALL = None
DISCOVERY_TOOLS = {"tool_search", "tool_describe", "tool_call"}
CPU_PREFIX = Path(f"{BASE}_forced")


def discovery_audit(row, expected, condition):
    requests = row.get("provider_requests") or []
    if not requests or not any("tool_call" in r.get("tools", []) for r in requests):
        return ORIGINAL_AUDIT(row, expected, condition)
    errors = []
    for request in requests:
        if set(request.get("tools", [])) != DISCOVERY_TOOLS:
            errors.append("discovery surface differs from the three native bridge tools")
        for name in ("max_tokens", "parallel_tool_calls", "seed"):
            if request.get(name) != row[name]:
                errors.append(f"wrong {name}")
    if expected["expected"] != "standard":
        plans = row.get("route_plans") or []
        if not plans or plans[0].get("route_tool") != expected["expected"]:
            errors.append("wrong active route")
        calls = [c for c in row.get("tool_calls", [])
                 if c["function"]["name"] == expected["expected"]]
        if len(calls) != 1 or json.loads(calls[0]["function"]["arguments"]) != {}:
            errors.append("expected one native unwrapped route call with empty arguments")
        results = [r for r in row.get("tool_results", [])
                   if r.get("name") == expected["expected"] and not r.get("is_error")]
        if len(results) != 1:
            errors.append("expected one successful routed result")
        else:
            details = results[0].get("details", {})
            if details.get("resolvedArguments") != expected.get("resolved"):
                errors.append("resolved arguments differ from parity")
            if details.get("route") != expected.get("kind") or details.get("validated") is not True:
                errors.append("route kind or validation marker differs from parity")
    return errors


ORIGINAL_AUDIT = host.framing_errors


def configure(plan, endpoint, *, home=HOME, sandbox=SANDBOX):
    host.ensure_marked_dir(home, host.HOME_MARKER)
    os.chmod(home, 0o700)
    plugins = home / "plugins"
    plugins.mkdir(exist_ok=True)
    link = plugins / "incise"
    target = ROOT / "plugins/hermes"
    if not link.exists():
        link.symlink_to(target, target_is_directory=True)
    assert link.resolve() == target.resolve()
    config = {
        "model": {"default": "inkling-2-mini-q3", "provider": "inkling-local",
                  "base_url": endpoint, "api_key": "local-benchmark"},
        "providers": {"inkling-local": {
            "base_url": endpoint, "api_key": "local-benchmark",
            "default_model": "inkling-2-mini-q3", "transport": "chat_completions",
            "extra_body": {"temperature": 0.6, "top_p": 0.95, "top_k": 0,
                           "min_p": 0.0, "repeat_penalty": 1.0,
                           "reasoning_effort": "none"}}},
        "plugins": {"enabled": ["incise"], "auto_update_check_hours": 0},
        "agent": {"context_length": 32768, "reasoning_effort": "none"},
        "auxiliary": {"title_generation": {"enabled": False}},
        "auth": {"adopt_external_logins": False},
    }
    (home / "config.yaml").write_text(json.dumps(config, indent=2) + "\n")
    launcher = home / "hermes-benchmark"
    launcher.write_text(f"#!{plan['hermes_python']}\nfrom hermes_cli.main import main\nmain()\n")
    launcher.chmod(0o700)
    return argparse.Namespace(
        condition=PROFILE, binary=plan["binary"], hermes=str(launcher),
        hermes_home=str(home), sandbox=str(sandbox),
        model_alias="inkling-2-mini-q3", backend_model="inkling-2-mini-q3",
        provider="inkling-local", max_tokens=2048, gemma_max_tokens=2048,
        minicpm_max_tokens=2048, run_budget=540, timeout=600)


class MockProvider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        self.reply({"object": "list", "data": [{"id": "inkling-2-mini-q3", "object": "model"}]})

    def reply(self, value):
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        global FALLBACK_CALL
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        CAPTURE.append(payload)
        append(Path(f"{CPU_PREFIX}_mock_provider.jsonl"), payload)
        tools = [tool for tool in payload.get("tools") or []
                 if tool["function"]["name"] not in DISCOVERY_TOOLS]
        bridge_args = None
        for message in reversed(payload.get("messages") or []):
            content = message.get("content")
            if isinstance(content, str) and content.startswith("Incise resolved this request. Hermes exposes"):
                bridge_args = json.loads(content.split("exactly ", 1)[1].split(". The host", 1)[0])
                break
            if isinstance(content, str) and content.startswith("The requested Incise operation already succeeded."):
                break
        if bridge_args is not None:
            tools = [{"function": {"name": "tool_call"}}]
        elif FALLBACK_CALL is not None and "messages" in payload:
            bridge_args = {"calls": [FALLBACK_CALL]}
            FALLBACK_CALL = None
            tools = [{"function": {"name": "tool_call"}}]
        if tools:
            assert len(tools) == 1, "routing did not narrow the provider tools"
            name = tools[0]["function"]["name"]
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": f"mock-{len(CAPTURE)}", "type": "function",
                "function": {"name": name, "arguments": json.dumps(bridge_args or {})}}]}
            finish = "tool_calls"
        else:
            message, finish = {"role": "assistant", "content": "Completed."}, "stop"
        envelope = {"id": f"mock-{len(CAPTURE)}", "object": "chat.completion", "created": 0,
                    "model": "inkling-2-mini-q3"}
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if payload.get("stream"):
            delta = dict(message)
            if "tool_calls" in delta:
                delta["tool_calls"] = [{**call, "index": i} for i, call in enumerate(delta["tool_calls"])]
            chunks = [
                {**envelope, "object": "chat.completion.chunk", "choices": [{"index": 0,
                    "delta": delta, "finish_reason": None}]},
                {**envelope, "object": "chat.completion.chunk", "choices": [{"index": 0,
                    "delta": {}, "finish_reason": finish}], "usage": usage},
            ]
            data = ("".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks)
                    + "data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.reply({**envelope, "choices": [{"index": 0, "message": message,
                       "finish_reason": finish}], "usage": usage})


def append(path, row):
    with path.open("a") as handle:
        handle.write(json.dumps(row) + "\n")


def main():
    global FALLBACK_CALL, CPU_PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["probe", "probe-auto", "held"])
    args = parser.parse_args()
    plan = json.loads(PLAN_PATH.read_text())
    host.framing_errors = discovery_audit
    host.PROFILES[PROFILE] = ("safe-routed" if args.stage == "probe" else "auto", "inkling")
    original_environment = host.request_environment

    def environment(*values, **kwargs):
        env = original_environment(*values, **kwargs)
        env.pop("INCISE_MODEL_FAMILY", None)
        env["HERMES_DISABLE_LAZY_INSTALLS"] = "1"
        return env

    host.request_environment = environment
    expected = host.route_expectations(Path(plan["route_parity"]))
    if args.stage in ("probe", "probe-auto"):
        CPU_PREFIX = Path(f"{BASE}_{'auto' if args.stage == 'probe-auto' else 'forced'}")
        server = ThreadingHTTPServer(("127.0.0.1", 0), MockProvider)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        run_id = uuid.uuid4().hex
        cpu_home = Path(f"/private/tmp/{NAME}_cpu_home_{run_id}")
        cpu_files = Path(f"/private/tmp/{NAME}_cpu_files_{run_id}")
        runtime = configure(plan, f"http://127.0.0.1:{server.server_port}/v1", home=cpu_home, sandbox=cpu_files)
        results = []
        try:
            for task in pi.load_tasks():
                if task["id"] not in ("add-row-aligned-repad", "check-task-nested", "insert-release-at-top", "get-whole-table"):
                    continue
                FALLBACK_CALL = pi.ideal_calls(task)[0] if task["id"] == "get-whole-table" else None
                row, graded = host.run_one(runtime, task, 3, 0, expected[task["id"]])
                results.append({"row": row, "grade": graded})
                append(Path(f"{CPU_PREFIX}_attempts.jsonl"), {"row": row, "grade": graded,
                       "provider_payloads": list(CAPTURE)})
                assert graded["outcome"] == "correct", graded
                assert not row["framing_errors"], row["framing_errors"]
            generation = [p for p in CAPTURE if "messages" in p]
            assert generation and all(p.get("model") == "inkling-2-mini-q3" and
                p.get("reasoning_effort") == "none" and p.get("temperature") == 0.6
                for p in generation), "model or native sampling configuration was not transmitted"
            suffix = "preflight_auto" if args.stage == "probe-auto" else "preflight_v2"
            pi.write_new_json(Path(f"{BASE}_{suffix}.json"), {
                "kind": "scripted actual-CLI qualification; no model inference",
                "cpu_home": str(cpu_home), "cpu_files": str(cpu_files),
                "results": results, "provider_payloads": CAPTURE})
        finally:
            server.shutdown()
            server.server_close()
        print("Hermes actual-CLI CPU qualification passed.")
        return
    assert Path(f"{BASE}_preflight_auto.json").exists(), "actual auto CPU host qualification required"
    assert json.load(urllib.request.urlopen("http://127.0.0.1:8081/props")) == plan["runtime"]
    assert pi.sha256_file(plan["binary"]) == plan["binary_sha256"]
    for path, expected_hash in {**plan["task_hashes"], **plan["treatment_hashes"]}.items():
        assert pi.sha256_file(ROOT / path) == expected_hash, f"qualification source changed: {path}"
    runtime = configure(plan, plan["endpoint"])
    raw_path, grades_path = Path(f"{BASE}.jsonl"), Path(f"{BASE}_graded.jsonl")
    done = {}
    if raw_path.exists():
        done = {r["task_id"]: r for r in map(json.loads, raw_path.read_text().splitlines())}
    for index, task in enumerate(pi.load_tasks(), 1):
        if task["id"] in done:
            continue
        for attempt in range(2):
            row, graded = host.run_one(runtime, task, 3, attempt, expected[task["id"]])
            append(raw_path, row)
            append(grades_path, graded)
            print(f"{index}/48 {task['id']} {graded['outcome']} {row['elapsed_s']}s "
                  f"audit={row['framing_errors']}", flush=True)
            if not row.get("error") or not pi.is_transport(row["error"]):
                break
        done[task["id"]] = graded
        if row["framing_errors"]:
            raise SystemExit("Hermes provider audit failed; preserve pool and investigate")
    grades = {r["task_id"]: r for r in map(json.loads, grades_path.read_text().splitlines())}
    harmful = [r["task_id"] for r in grades.values()
               if r.get("document_outcome") not in (None, "correct")]
    raw_rows = {r["task_id"]: r for r in map(json.loads, raw_path.read_text().splitlines())}
    provider_errors = [r["task_id"] for r in raw_rows.values()
                       if r.get("error") or r.get("framing_errors") or not r.get("provider_requests")]
    report = {"n": len(grades), "outcomes": dict(Counter(r["outcome"] for r in grades.values())),
              "incorrect_changed_documents": harmful,
              "provider_errors": provider_errors,
              "families": {f: dict(Counter(r["outcome"] for r in grades.values() if r["family"] == f))
                           for f in sorted({r["family"] for r in grades.values()})}}
    report["adoption_gate_passed"] = bool(len(grades) == 48 and not harmful and not provider_errors and
        report["outcomes"].get("correct", 0) >= 47 and
        all(grades[t]["outcome"] == "correct" for t in plan["target_tasks"]))
    Path(f"{BASE}_analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
