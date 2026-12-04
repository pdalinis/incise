"""Compare opt-in tool-only generation on fixed recorded contexts; execute no calls."""
import argparse
import copy
import datetime
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

from sensenova_deadline_v1 import read_response, remaining
from sensenova_named_tool_choice_probe_v1 import parse


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def payload_for(original, seed, strict):
    payload = copy.deepcopy(original)
    assert "incise_tool_only" not in payload["chat_template_kwargs"]
    payload["seed"] = seed
    if strict:
        payload["chat_template_kwargs"]["incise_tool_only"] = True
    return payload


def assess(body, expected, strict):
    message, finish = parse(body, True)
    reasoning = []
    done = False
    for line in body.splitlines():
        if line == "data: [DONE]":
            done = True
        elif line.startswith("data: "):
            chunk = json.loads(line[6:])
            if chunk.get("error"):
                raise ValueError("Error in streamed response")
            for choice in chunk.get("choices", []):
                if choice.get("index", 0) != 0:
                    raise ValueError("Unexpected extra choice")
                delta = choice.get("delta", {})
                for key, value in delta.items():
                    if key not in {"role", "content", "tool_calls"} and value:
                        reasoning.append({"field": key, "value": value})
    calls = message.get("tool_calls", [])
    exact = len(calls) == 1 and calls[0]["function"].get("name") == expected
    if exact:
        exact = json.loads(calls[0]["function"].get("arguments", "")) == {}
    empty = not message.get("content", "").strip() and not reasoning
    return {"message": message, "finish_reason": finish, "stream_done": done,
            "extra_delta_fields": reasoning, "exact_named_empty_action": exact,
            "no_generated_prose_or_reasoning": empty,
            "endpoint_satisfied": done and finish == "tool_calls" and exact and (empty or not strict)}


def run(plan_path):
    plan = json.loads(plan_path.read_text())
    assert digest(__file__) == plan["runner_sha256"]
    root = Path(__file__).resolve().parents[1]
    for name, expected in plan["source_sha256"].items():
        assert digest(root / name) == expected, name
    assert digest(plan["binary"]) == plan["binary_sha256"]
    output = Path(plan["output"])
    assert not output.exists(), "Never overwrite a run"

    def get(path):
        with urllib.request.urlopen(plan["endpoint"] + path, timeout=5) as response:
            return json.load(response)

    assert get("/props") == plan["runtime"], "Exact captured runtime metadata changed"
    assert all(not slot["is_processing"] for slot in get("/slots"))
    output.mkdir()
    (output / "plan.json").write_bytes(plan_path.read_bytes())
    rows = []
    deadline = time.time() + plan["overall_timeout_s"]
    stopped = None
    for case in plan["cases"]:
        assert time.time() < deadline, "Overall deadline; no next request"
        payload = payload_for(plan["contexts"][case["context"]], case["seed"], case["strict"])
        request_bytes = json.dumps(payload).encode()
        assert hashlib.sha256(request_bytes).hexdigest() == case["request_sha256"]
        (output / (case["id"] + "-request.json")).write_bytes(request_bytes + b"\n")
        started = time.monotonic()
        status, body, error = None, "", None
        try:
            request = urllib.request.Request(plan["endpoint"] + "/v1/chat/completions", data=request_bytes,
                                             headers={"Content-Type": "application/json"})
            request_deadline = min(deadline, time.time() + plan["request_timeout_s"])
            with urllib.request.urlopen(request, timeout=remaining(request_deadline)) as response:
                status = response.status
                body = read_response(response, request_deadline).decode()
        except urllib.error.HTTPError as failure:
            status, body, error = failure.code, failure.read().decode(), str(failure)
        except Exception as failure:
            error = repr(failure)
        path = output / (case["id"] + "-response.txt")
        path.write_text(body)
        analysis = {"endpoint_satisfied": False}
        if status == 200 and error is None:
            try:
                analysis = assess(body, case["expected"], case["strict"])
            except Exception as failure:
                error = "Response assessment: " + repr(failure)
        row = {"case": case, "status": status, "error": error,
               "elapsed_s": round(time.monotonic() - started, 3),
               "request_sha256": hashlib.sha256(request_bytes).hexdigest(),
               "response_sha256": digest(path), **analysis}
        rows.append(row)
        with (output / "raw.jsonl").open("a") as stream:
            stream.write(json.dumps(row) + "\n")
        print(json.dumps({"case": case["id"], "status": status,
                          "satisfied": row["endpoint_satisfied"], "elapsed_s": row["elapsed_s"]}), flush=True)
        if error or not row["endpoint_satisfied"]:
            stopped = case["id"]
            break
        assert get("/props") == plan["runtime"]
        assert all(not slot["is_processing"] for slot in get("/slots"))
    result = {"decision": "PASS scoped protocol comparison" if len(rows) == len(plan["cases"]) and not stopped else "FAIL or INCOMPLETE protocol comparison",
              "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "planned_responses": len(plan["cases"]), "actual_responses": len(rows),
              "strict_responses": sum(row["case"]["strict"] for row in rows),
              "strict_passes": sum(row["case"]["strict"] and row["endpoint_satisfied"] for row in rows),
              "stopped": stopped, "plan_sha256": digest(plan_path),
              "raw_sha256": digest(output / "raw.jsonl"), "tool_executions": 0,
              "scope": "Fixed authentic historical contexts and fresh seeds, complete actual output retained. No generated response executes or enters a later context. Protocol shape/call identity only, not host workflow correctness, factual accuracy, latency qualification or release support."}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    return 0 if not stopped and len(rows) == len(plan["cases"]) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    raise SystemExit(run(parser.parse_args().plan))
