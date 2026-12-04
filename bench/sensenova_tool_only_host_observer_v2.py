"""Transport/evidence support for current complete-write strict-mode qualification; old observer unchanged."""
import copy
import json
import struct
import urllib.error
import urllib.request

from sensenova_tool_only_protocol_v2 import assess_raw

ELIGIBLE = {
    "approval_request_target", "table_query", "section_rename_target", "section_replace_target",
    "section_insert_target", "section_append_target", "section_delete_target", "section_set_level_target",
    "frontmatter_clear", "frontmatter_set_string", "frontmatter_set_integer", "frontmatter_set_boolean",
    "frontmatter_create_target", "frontmatter_delete_target", "frontmatter_release_target", "list_remove_target",
    "list_append_target", "list_set_checked_target", "table_add_row_target", "table_delete_row_target",
    "table_update_cell_target",
}


def metadata(handler, plan, pool, stage, payload=None):
    base = plan["endpoint"].removesuffix("/v1")
    sent = copy.deepcopy(payload)
    if stage == "cpu" and plan.get("cpu_ignore_tool_only") and sent is not None:
        sent.get("chat_template_kwargs", {}).pop("incise_tool_only", None)
    request = urllib.request.Request(base + handler.path, data=json.dumps(sent).encode() if sent is not None else None,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as failure:
        status, body = failure.code, failure.read()
    if handler.path == "/props" and status == 200 and json.loads(body) != plan["runtime"]:
        status, body = 412, b'{"error":"Serving runtime changed after committed preparation"}'
    record = {"method": "POST" if payload is not None else "GET", "path": handler.path,
              "request": payload, "forwarded_metadata_request": sent, "status": status,
              "body": body.decode(), "actual_model_requests": 0,
              "cpu_ignored_flag_fault": stage == "cpu" and bool(plan.get("cpu_ignore_tool_only"))}
    with (pool / "capability-http.jsonl").open("a") as stream:
        stream.write(json.dumps(record) + "\n")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def sampling_matches(payload, plan):
    expected = copy.deepcopy(plan["sampling"])
    choice = payload.get("tool_choice")
    name = choice.get("function", {}).get("name") if isinstance(choice, dict) else None
    if plan.get("strict_tool_only") and name in ELIGIBLE:
        expected["chat_template_kwargs"]["incise_tool_only"] = True
    return all(payload.get(key) == value for key, value in expected.items())


def capture(record, plan):
    try:
        with urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/slots", timeout=5) as response:
            slots = json.load(response)
        record["native_slots"] = slots
        assert len(slots) == 1 and slots[0]["is_processing"] is False
        slot, payload = slots[0], record["payload"]
        assert isinstance(slot["generated"], str) and slot["prompt"]
        for key in ["seed", "temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty"]:
            expected = payload[key] if key in {"seed", "top_k"} else struct.unpack("f", struct.pack("f", payload[key]))[0]
            assert slot["params"][key] == expected, key
        assert slot["params"]["n_predict"] == payload["max_tokens"] == 4096
        strict = payload.get("chat_template_kwargs", {}).get("incise_tool_only") is True
        if strict:
            evidence = assess_raw(slot, payload, payload["tool_choice"]["function"]["name"], True)
            assert evidence["raw_endpoint_satisfied"], "Generated prose outside the selected action"
            record["strict_raw_evidence"] = evidence
        record["native_capture_ok"] = True
    except Exception as failure:
        record["native_capture_ok"] = False
        record["native_capture_error"] = repr(failure)
