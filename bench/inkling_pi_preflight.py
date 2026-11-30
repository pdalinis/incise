#!/usr/bin/env python3
"""Script actual Pi callbacks and prove the corrected allowlist retains control bytes."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import uuid

import inkling_routing_v2 as candidate
base = candidate.base
host, pi = base.host, base.pi
CAPTURE = []
CALLS = []


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        CAPTURE.append(payload)
        if CALLS:
            call = CALLS.pop(0)
            delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": f"cpu-{len(CAPTURE)}",
                     "type": "function", "function": {"name": call["name"],
                     "arguments": json.dumps(call["arguments"])}}]}
            finish = "tool_calls"
        else:
            delta, finish = {"role": "assistant", "content": "Completed."}, "stop"
        envelope = {"id": f"cpu-{len(CAPTURE)}", "object": "chat.completion.chunk",
                    "created": 0, "model": "inkling-2-mini-q3"}
        chunks = [{**envelope, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                  {**envelope, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}]
        body = ("".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto", action="store_true")
    parser.add_argument("--extension")
    parser.add_argument("--version", choices=["v2", "v3", "v4"], default="v2")
    options = parser.parse_args()
    selected_candidate = candidate
    if options.version == "v3":
        import inkling_routing_v3
        selected_candidate = inkling_routing_v3
    elif options.version == "v4":
        import inkling_routing_v4
        selected_candidate = inkling_routing_v4
    plan = json.loads(base.PLAN_PATH.read_text())
    host.MODEL, host.PROFILES = base.MODEL, base.PROFILES
    server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    args = argparse.Namespace(condition="standard", binary=plan["binary"],
        pi_sdk=str(pi.DEFAULT_PI_SDK), worker=str(pi.DEFAULT_WORKER), node="node",
        endpoint=f"http://127.0.0.1:{server.server_port}/v1", sandbox=plan["sandbox"],
        timeout=120, thinking="off", max_tokens=2048, parallel_tool_calls="default")
    original_request = host.worker_request

    def request(*values):
        result = original_request(*values)
        result["recordProviderPayloads"] = True
        if options.extension:
            result["extension"] = str(Path(options.extension).resolve())
        return result

    host.worker_request = request
    tasks = {t["id"]: t for t in pi.load_tasks()}
    results = []
    try:
        # The control cwd can be a live trial workspace. Never reset it or
        # execute a tool there: only render one provider request with a fake
        # no-tool answer, storing SDK state in this probe's private directory.
        cpu_sandbox = Path(f"/private/tmp/incise-{base.NAME}-cpu-{uuid.uuid4().hex}")
        host.ensure_sandbox(cpu_sandbox)
        task = tasks["delete-row-aligned"]
        content = host.read_text(base.ROOT / task["fixture"])
        proof = request(args, task, 1, pi.prompt_for(task, content))
        proof["agentDir"] = str(cpu_sandbox / "control-agent")
        Path(proof["agentDir"]).mkdir()
        response = host.call_worker(args, proof)
        assert not response.get("tool_calls"), "control rendering must never execute a tool"
        original = json.loads(base.CONTROL_REFERENCE[0].read_text().splitlines()[0])
        expected = original["provider_requests"][0]["payload"]
        assert CAPTURE[0] == expected, "new allowlist changed the standard control payload"
        print("Standard first provider payload is byte-equivalent as JSON.", flush=True)
        args.sandbox = str(cpu_sandbox)
        assert Path(args.sandbox).resolve() != Path(plan["sandbox"]).resolve()
        for task_id, tool in [
            ("delete-row-aligned", "table_delete_row_target"),
            ("update-cell-multi-table", "table_update_cell_target"),
            ("delete-install-macos", "section_delete_target"),
            ("insert-release-at-top", "section_insert_target"),
            *(([("check-task-nested", "list_set_checked_target")]) if options.version == "v4" else []),
        ]:
            args.condition = "auto" if options.auto else "routed"
            CALLS.append({"name": tool, "arguments": {}})
            row, grade = host.run_one(args, tasks[task_id], 1)
            results.append({"row": row, "grade": grade})
            assert row["provider_requests"][0]["tools"] == [tool], row["provider_requests"]
            if options.extension or options.version in ("v3", "v4"):
                system = row["provider_requests"][0]["system_prompt"]
                assert "- md_tables:" not in system and "- table_edit:" not in system, system
                assert "incise_route" in system and tool in system, system
                if options.version == "v4" and task_id == "check-task-nested":
                    assert "checked=false" in system and "child pending" in system, system
                elif options.version == "v4":
                    earlier = base.load(Path(f"{selected_candidate.PRIOR_BASE}.jsonl"))[(task_id, 1)]
                    actual = row["provider_requests"][0]["payload"]
                    normalized = json.loads(json.dumps(actual).replace(str(cpu_sandbox), plan["sandbox"]))
                    assert normalized == earlier["provider_requests"][0]["payload"], task_id
            assert grade["outcome"] == "correct" and grade["document_outcome"] == "correct", grade
            print(task_id, "actual SDK callback correct", flush=True)
        suffix = "prototype_preflight" if options.extension else "preflight_auto" if options.auto else "preflight"
        pi.write_new_json(Path(f"{base.BASE}_{suffix}.json"), {
            "kind": "scripted actual-Pi SDK; no model inference",
            "control_payload_equal": True, "complete_allowlist": host.ALL_TOOLS,
            "results": results, "provider_payloads": CAPTURE,
            "base_harness_sha256": base.digest(base.__file__),
            "wrapper_sha256": base.digest(selected_candidate.__file__),
            "preflight_sha256": base.digest(__file__),
        })
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
