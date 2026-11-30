"""Paired-seed check of the SenseNova completed-operation context revision."""

import argparse
from collections import Counter
import copy
import hashlib
import json
import os
import shutil
import re
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import urllib.request

import ceiling
import ornith_full as host
import pi_composition as pi

ROOT = Path(__file__).resolve().parents[1]
PLAN_FILE = ROOT / "bench/sensenova_loop_9b_q8_pi_candidate_v2_20261130_plan.json"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def setup(plan):
    recipe = json.loads((ROOT / plan["provider_example"]).read_text())["providers"]["sensenova-local"]
    assert recipe["baseUrl"] == plan["endpoint"] and recipe["api"] == "openai-completions"
    assert recipe["models"] == [plan["model_definition"]]
    host.MODEL = recipe["models"][0]
    host.PROFILES = {"native-auto": "auto", "forced-safe-routed": "safe-routed"}
    # Same pre-existing ordinal-read correction used by Hermes and the Inkling audit.
    host.ROUTED_TABLE_TASKS = host.ROUTED_TABLE_TASKS | {"get-ordinal-table"}
    host.ALL_TOOLS = host.ALL_TOOLS + ["section_delete_target", "table_add_row_target",
        "table_delete_row_target", "table_update_cell_target"]
    private = Path(tempfile.mkdtemp(prefix="incise-sensenova-pi-", dir="/private/tmp"))
    extension = private / "extension"
    shutil.copytree(ROOT / "plugins/pi/extension", extension)
    shutil.copyfile(ROOT / "plugins/pi/package.json", private / "package.json")
    shutil.copytree(ROOT / "plugins/pi/skills", private / "skills")
    (private / "node_modules").symlink_to(ROOT / "plugins/pi/node_modules", target_is_directory=True)
    index = extension / "index.ts"
    assert digest(index) == digest(ROOT / "plugins/pi/extension/index.ts")
    assert digest(index) == plan["source_sha256"]["plugins/pi/extension/index.ts"]
    wrapper = private / "incise"
    wrapper.write_bytes((ROOT / "bench/sensenova_checking_cli.py").read_bytes())
    wrapper.chmod(0o755)
    os.environ["SENSENOVA_REAL_INCISE"] = plan["binary"]
    os.environ["SENSENOVA_CHECK_TRACE"] = str(private / "checks.jsonl")
    args = argparse.Namespace(condition="native-auto", binary=str(wrapper),
        pi_sdk=plan["pi_sdk"], worker=str(ROOT / "bench/pi_trial.mjs"), node="node",
        endpoint=plan["endpoint"], sandbox=str(private / "fixtures"), timeout=360,
        thinking="on" if plan["model_definition"]["samplingParams"]["chat_template_kwargs"]["enable_thinking"] else "off", max_tokens=4096, parallel_tool_calls="default")
    original = host.worker_request

    def request(*values):
        result = original(*values)
        result["extension"] = str(extension / "index.ts")
        result["recordProviderPayloads"] = True
        result["tools"] = host.ALL_TOOLS
        return result

    host.worker_request = request
    return args, private


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["cpu", "run"])
    parser.add_argument("--plan", type=Path, default=PLAN_FILE)
    options = parser.parse_args()
    plan = json.loads(options.plan.read_text())
    thinking = plan["model_definition"]["samplingParams"]["chat_template_kwargs"]["enable_thinking"]
    args, private = setup(plan)
    tasks = host.load_tasks()
    rows = []
    output = Path(plan["results_dir"])
    if options.mode == "run":
        for file, value in plan["source_sha256"].items():
            assert digest(ROOT / file) == value, file
        assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip()
        assert not output.exists()
        output.mkdir()
        (output / "plan.json").write_bytes(options.plan.read_bytes())
        (output / "executor_commit.txt").write_text(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True))
    conditions = plan.get("cpu_conditions", plan["conditions"]) if options.mode == "cpu" else plan["conditions"]
    work = [(condition, name) for condition, names in conditions.items() for name in names]
    stop_reason = None
    incomplete = 0
    if options.mode == "run":
        assert not Path(plan["operator_stop_file"]).exists(), "Stale operator stop marker"
    if options.mode == "cpu":
        assert not Path(plan["cpu_evidence"]).exists(), "Never overwrite CPU evidence"
    for condition, name in work:
        args.condition = condition
        task = tasks[name]
        if options.mode == "cpu":
            host.reset_sandbox(args.sandbox, task)
            proof = copy.deepcopy(task)
            if name == "delete-install-macos":
                proof["ideal_calls"][0]["args"]["subtree"] = True
            calls = []
            for ideal in ceiling._ideal_calls(proof):
                tool, values = ceiling.as_tool_call(proof, "compose_5", ideal)
                for address in ("section", "table", "list"):
                    if isinstance(values.get(address), str):
                        values[address] = {"heading": values[address]}
                calls.append({"name": tool, "arguments": values})
            request = host.worker_request(args, task, plan["seed"],
                pi.prompt_for(task, host.read_text(ROOT / task["fixture"])))
            class Provider(BaseHTTPRequestHandler):
                def log_message(self, *_):
                    pass

                def do_POST(self):
                    payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    for key, value in {"model": plan["model_definition"]["id"], "seed": plan["seed"],
                        "max_tokens": 4096, "temperature": 1.0, "top_p": 0.95, "top_k": 0, "min_p": 0.0}.items():
                        assert payload.get(key) == value, (key, payload.get(key), value)
                    assert payload.get("chat_template_kwargs", {}).get("enable_thinking") is thinking
                    if not self.server.sent:
                        self.server.sent = True
                        tools = payload.get("tools", [])
                        if len(tools) == 1:
                            fn = tools[0]["function"]
                            assert not fn["parameters"].get("properties"), fn
                            selected = [{"name": fn["name"], "arguments": {}}]
                        else:
                            selected = calls
                        delta = {"role": "assistant", "tool_calls": [{"index": i, "id": "cpu-"+str(i),
                            "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                            for i, c in enumerate(selected)]}
                        finish = "tool_calls"
                    else:
                        delta, finish = {"role": "assistant", "content": "Completed."}, "stop"
                    event = {"id": "cpu", "object": "chat.completion.chunk", "created": 0,
                             "model": plan["model_definition"]["id"]}
                    chunks = [{**event, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                              {**event, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}]
                    body = ("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
            server.sent = False
            threading.Thread(target=server.serve_forever, daemon=True).start()
            request["endpoint"] = f"http://127.0.0.1:{server.server_port}/v1"
            try:
                response = host.call_worker(args, request)
            finally:
                server.shutdown()
                server.server_close()
            assert not response.get("error") and not response.get("capped"), response
            before = host.read_text(ROOT / task["fixture"])
            after = host.read_text(Path(args.sandbox) / task["fixture"])
            assert host.grade_row(task, response, before, after)[0] == "correct", (name, response)
            payloads = response["provider_requests"]
            for entry in payloads:
                text = entry["payload"]["messages"][0]["content"]
                block = re.search(r"<tools>(.*?)</tools>", text, re.S)
                assert block is not None
                assert re.findall(r"^- (\w+):", block.group(1), re.M) == entry["tools"], "Prompt/API menu mismatch"
            bound_menu = len(payloads[0]["tools"]) == 1
            for index, entry in enumerate(payloads):
                messages = entry["payload"]["messages"]
                assert messages[0]["role"] == "system" and sum(m["role"] == "system" for m in messages) == 1
                marked = plan["completion_prompt_text"] in messages[0]["content"]
                assert marked == (bound_menu and index > 0), "Completion context transition missing or premature"
            rows.append({"task": name, "condition": condition, "ok": True,
                         "menus": [r["tools"] for r in payloads], "provider_requests": payloads})
        else:
            firstpass = json.loads((ROOT / "bench/results/sensenova_loop_9b_q8_firstpass_v2_20261130/analysis.json").read_text())
            assert firstpass["completed"] == 90 and firstpass["stop"] is None
            with urllib.request.urlopen("http://127.0.0.1:8081/props", timeout=8) as reply:
                props = json.load(reply)
            assert all(props.get(k) == v for k, v in plan["runtime_signature"].items()), "Runtime changed"
            started = datetime.now(timezone.utc).isoformat()
            row, graded = host.run_one(args, task, plan["seed"])
            row["started_at_utc"] = started
            requests = row.get("provider_requests") or []
            errors = []
            for request in requests:
                payload = request.get("payload", {})
                menu = request["tools"]
                valid = sorted(menu) == sorted(host.STANDARD_TOOLS)
                if condition == "forced-safe-routed":
                    valid = valid or not menu or (len(menu) == 1 and menu[0] in host.ALL_TOOLS
                                                 and menu[0] not in host.STANDARD_TOOLS)
                if not valid:
                    errors.append("Native tool menu changed")
                block = re.search(r"<tools>(.*?)</tools>", payload["messages"][0]["content"], re.S)
                if block is None or re.findall(r"^- (\w+):", block.group(1), re.M) != menu:
                    errors.append("Prompt/API menu mismatch")
                for key, value in {"model": plan["model_definition"]["id"], "seed": plan["seed"], "max_tokens": 4096,
                    "temperature": 1.0, "top_p": 0.95, "top_k": 0, "min_p": 0.0}.items():
                    if payload.get(key) != value:
                        errors.append("Provider mismatch: " + key)
                if payload.get("chat_template_kwargs", {}).get("enable_thinking") is not thinking:
                    errors.append("Template thinking setting mismatch")
            results = {result["tool_call_id"]: result for result in row.get("tool_results", [])}
            bound = [call for call in row.get("tool_calls", [])
                     if call.get("function", {}).get("name") not in host.STANDARD_TOOLS
                     and call.get("id") in results and not results[call["id"]].get("is_error")]
            for index, request in enumerate(requests):
                prior_success = any(call.get("id") in results and not results[call["id"]].get("is_error")
                    and call.get("function", {}).get("name") not in host.STANDARD_TOOLS
                    for turn in row.get("turns", [])[:index] for call in turn.get("tool_calls", []))
                marked = plan["completion_prompt_text"] in request["payload"]["messages"][0]["content"]
                if marked != prior_success:
                    errors.append("Completion context transition missing or premature")
            if len(bound) > 1:
                errors.append("More than one successful bound route")
            if any(json.loads(call["function"]["arguments"]) != {} for call in bound):
                errors.append("Successful bound route received nonempty arguments")
            first_menu = requests[0]["tools"] if requests else []
            routed = len(first_menu) == 1 and first_menu[0] not in host.STANDARD_TOOLS
            stopped = bool(row.get("turns")) and row["turns"][-1].get("finish_reason") == "stop"
            passed = (graded["outcome"] == "correct" and not row.get("error") and stopped
                      and bool(row.get("final_content", "").strip()) and bool(requests) and not errors)
            passed = passed and (not routed or len(bound) == 1)
            markup = any(token in row.get("final_content", "") for token in ("<tool_call", "<function="))
            clean = passed and not markup
            result = {"raw": row, "grade": graded, "surface_errors": errors, "workflow": passed,
                      "routed": routed, "successful_bound_calls": len(bound),
                      "unexecuted_tool_markup": markup, "clean_mechanical_completion": clean}
            rows.append(result)
            with (output / "raw.jsonl").open("a") as handle:
                handle.write(json.dumps(result) + "\n")
            print(name, graded["outcome"], "clean completion", clean, "seconds", row.get("elapsed_s"), flush=True)
            if row.get("error") or errors or graded.get("document_outcome") not in (None, "correct"):
                stop_reason = "Host, surface or changed-document failure"
                break
            if markup:
                stop_reason = "Unexecuted final tool markup"
                break
            incomplete += not clean
            if incomplete >= 2:
                stop_reason = "Two incomplete mechanical completions"
                break
            marker = Path(plan["operator_stop_file"])
            if marker.exists():
                stop_reason = "Operator completion review: " + marker.read_text().strip()
                break
    trace = private / "checks.jsonl"
    checks = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
    if options.mode == "cpu":
        file = Path(plan["cpu_evidence"])
        file.write_text(json.dumps({"model_requests": 0, "cases": rows, "post_mutation_checks": checks}, indent=2) + "\n")
        print("Actual Pi CPU callbacks:", len(rows), "passed; model requests: 0")
    else:
        (output / "post_mutation_checks.json").write_text(json.dumps(checks, indent=2) + "\n")
        summary = {"completed": len(rows), "planned": len(work),
            "outcomes": dict(Counter(row["grade"]["outcome"] for row in rows)),
            "workflows": sum(row["workflow"] for row in rows),
            "clean_mechanical_completions": sum(row["clean_mechanical_completion"] for row in rows),
            "stop": stop_reason,
            "scope": "Paired-seed targeted completion-context check; manual completion review required; broader qualification unverified"}
        (output / "analysis.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
