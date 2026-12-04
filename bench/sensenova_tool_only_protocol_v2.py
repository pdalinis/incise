"""Compare opt-in tool-only generation on fixed recorded contexts; execute no calls."""
import argparse
import copy
import datetime
import hashlib
import json
import struct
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


def assess_raw(slot, payload, expected, strict):
    assert slot["is_processing"] is False
    assert isinstance(slot["prompt"], str) and slot["prompt"]
    assert isinstance(slot["generated"], str)
    params = slot["params"]
    for key in ["seed", "temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty"]:
        expected_value = payload[key] if key in {"seed", "top_k"} else struct.unpack("f", struct.pack("f", payload[key]))[0]
        assert params[key] == expected_value, (key, params.get(key), expected_value)
    assert params["n_predict"] == payload["max_tokens"] == 4096
    assert params["generation_prompt"] and params["grammar"]
    expected_raw = f"<tool_call>\n<function={expected}>\n</function>\n</tool_call>"
    only_action = slot["generated"].strip() == expected_raw
    return {"actual_prompt_sha256": hashlib.sha256(slot["prompt"].encode()).hexdigest(),
            "raw_generation_sha256": hashlib.sha256(slot["generated"].encode()).hexdigest(),
            "raw_generated_text": slot["generated"], "raw_generation_only_selected_action": only_action,
            "actual_slot_params_match": True, "slot_task_id": slot["id_task"],
            "raw_endpoint_satisfied": only_action or not strict}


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
    pairs = {}
    deadline = time.time() + plan["overall_timeout_s"]
    stopped = None
    for case in plan["cases"]:
        assert time.time() < deadline, "Overall deadline; no next request"
        payload = payload_for(plan["contexts"][case["context"]], case["seed"], case["strict"])
        request_bytes = json.dumps(payload).encode()
        assert hashlib.sha256(request_bytes).hexdigest() == case["request_sha256"]
        (output / (case["id"] + "-request.json")).write_bytes(request_bytes + b"\n")
        started = time.monotonic()
        status, body, error, response_bytes = None, "", None, b""
        try:
            request = urllib.request.Request(plan["endpoint"] + "/v1/chat/completions", data=request_bytes,
                                             headers={"Content-Type": "application/json"})
            request_deadline = min(deadline, time.time() + plan["request_timeout_s"])
            with urllib.request.urlopen(request, timeout=remaining(request_deadline)) as response:
                status = response.status
                response_bytes = read_response(response, request_deadline)
                body = response_bytes.decode()
        except urllib.error.HTTPError as failure:
            status, response_bytes, error = failure.code, failure.read(), str(failure)
        except Exception as failure:
            if hasattr(failure, "partial"):
                response_bytes = failure.partial
                status = getattr(failure, "code", status)
            error = repr(failure)
        path = output / (case["id"] + "-response.txt")
        path.write_bytes(response_bytes)
        analysis = {"endpoint_satisfied": False}
        if status == 200 and error is None:
            try:
                analysis = assess(body, case["expected"], case["strict"])
                slots = get("/slots")
                (output / (case["id"] + "-slots.json")).write_text(json.dumps(slots, indent=2) + "\n")
                assert len(slots) == 1
                raw_evidence = assess_raw(slots[0], payload, case["expected"], case["strict"])
                assert all(row.get("slot_task_id") != raw_evidence["slot_task_id"] for row in rows)
                pair = (case["context"], case["seed"])
                params = {key: value for key, value in slots[0]["params"].items() if key not in {"grammar", "grammar_triggers"}}
                evidence = (raw_evidence["actual_prompt_sha256"], params)
                if pair in pairs:
                    assert pairs[pair] == evidence, "Unexpected prompt or non-grammar parameter drift within pair"
                pairs[pair] = evidence
                analysis.update(raw_evidence)
                analysis["endpoint_satisfied"] &= raw_evidence["raw_endpoint_satisfied"]
            except Exception as failure:
                error = "Response assessment: " + repr(failure)
                analysis["endpoint_satisfied"] = False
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
