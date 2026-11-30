"""Frozen initial SenseNova diagnostic. No model-specific product profile changes."""

import argparse
from collections import Counter, defaultdict
import copy
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import threading
import time
import urllib.request

import armb
import armc
import ceiling
import grade
import inkling_firstpass as initial
import runner

ROOT = Path(__file__).resolve().parents[1]
NAME = "sensenova_loop_9b_q8_firstpass_20261130"
PLAN_PATH = ROOT / "bench" / (NAME + "_plan.json")
PLAN = None
CAPTURE = []
JOURNAL = None
VALIDATIONS = []
ORIGINAL_EXECUTE = armc.execute


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def get(path):
    with urllib.request.urlopen(PLAN["server"] + path, timeout=8) as response:
        return json.load(response)


def signature(props):
    return {key: props.get(key) for key in ["model_alias", "model_path", "model_ftype",
        "total_slots", "build_info", "chat_template", "chat_template_caps", "default_generation_settings"]}


def idle():
    for _ in range(60):
        if not any(slot.get("is_processing") for slot in get("/slots")):
            return
        time.sleep(0.5)
    raise RuntimeError("Server remains busy; do not cancel another client's work")


def call(endpoint, payload, overrides=None):
    assert signature(get("/props")) == PLAN["runtime_signature"], "Runtime changed; stop"
    idle()
    request = copy.deepcopy(payload)
    request.update(PLAN["sampling"])
    request.update(model=PLAN["model"], seed=PLAN["seed"], stream=False)
    if overrides:
        request.update(overrides)
    slots = {}
    errors = []
    stop = threading.Event()

    def observe():
        while not stop.is_set():
            try:
                for slot in get("/slots"):
                    if slot.get("is_processing"):
                        slots.setdefault(str(slot.get("id_task")), slot)
            except Exception as error:
                errors.append(repr(error))
            stop.wait(0.2)

    observer = threading.Thread(target=observe, daemon=True)
    observer.start()
    entry = {"started_at": now(), "request": request}
    try:
        response, elapsed = runner.call(endpoint, request, timeout=180)
        entry.update(response=response, elapsed_s=elapsed)
        return response, elapsed
    except Exception as error:
        entry["error"] = repr(error)
        raise
    finally:
        stop.set()
        observer.join(timeout=9)
        entry.update(slots=list(slots.values()), slot_observation_errors=errors)
        CAPTURE.append(entry)
        if JOURNAL is not None:
            append(JOURNAL, entry)
        idle()


def append(path, row):
    with path.open("a") as handle:
        handle.write(json.dumps(row) + "\n")


def checked_execute(binary, sandbox, op, arguments):
    result = ORIGINAL_EXECUTE(binary, sandbox, op, arguments)
    if result[2] == 0:
        argv, error = armc._argv(binary, sandbox, op, arguments)
        assert error is None
        checked = subprocess.run([binary, "check", argv[2], "--json"], cwd=sandbox.root,
                                 text=True, capture_output=True, timeout=30, check=True)
        VALIDATIONS.append({"op": op, "report": json.loads(checked.stdout)})
    return result


def direct_audit(task, row):
    with (ROOT / task["fixture"]).open(newline="") as handle:
        before = handle.read()
    after = before
    errors = []
    for call in row.get("tool_calls") or []:
        try:
            function = call["function"]
            assert function["name"] == "patch", "not a patch call"
            args = json.loads(function["arguments"])
            assert args.get("path") == task["fixture"], "wrong model-named path"
            after, count, strategy, error = grade.fuzzy_find_and_replace(
                after, args["old_string"], args["new_string"], bool(args.get("replace_all")))
            if error or not count:
                errors.append(error or "no match")
        except Exception as error:
            errors.append(repr(error))
    outcome, detail = grade.check_result(task, before, after)
    return {"outcome": outcome, "detail": detail, "errors": errors, "changed": before != after,
            "final_sha256": hashlib.sha256(after.encode()).hexdigest()}


def tasks():
    result = []
    for family, digest in PLAN["task_hashes"].items():
        file = ROOT / "bench/tasks" / (family + ".json")
        assert sha(file) == digest, file
        result.extend((family, task) for task in json.loads(file.read_text())["tasks"])
    return result


def cpu_ceiling():
    results = []
    for family, task in tasks():
        ideal = copy.deepcopy(task)
        if ideal["id"] == "delete-install-macos":
            ideal["ideal_calls"][0]["args"]["subtree"] = True
        calls = []
        for item in ceiling._ideal_calls(ideal):
            name, arguments = ceiling.as_tool_call(ideal, "compose_5", item)
            assert name is not None, arguments
            calls.append({"type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}})
        outcome, detail = armc.grade_one(task, {"tool_calls": calls}, PLAN["binary"])
        results.append({"family": family, "task": task["id"], "outcome": outcome, "detail": detail})
    assert all(row["outcome"] == "correct" for row in results), results
    return results


def protocol(output):
    tool = {"type": "function", "function": {"name": "probe_echo", "description": "Return an inspection receipt.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}}
    messages = [{"role": "system", "content": "Use the supplied tool when requested."},
        {"role": "user", "content": "Call probe_echo once with no arguments. After its result, reply with exactly the receipt it returns."}]
    response, elapsed = call(PLAN["endpoint"], {"messages": messages, "tools": [tool], "tool_choice": "auto"}, {"max_tokens": 1024})
    parsed = response["choices"][0]["message"]
    calls = parsed.get("tool_calls") or []
    empty_ok = len(calls) == 1 and calls[0]["function"]["name"] == "probe_echo" and json.loads(calls[0]["function"]["arguments"]) == {}
    append(output, {"probe": "empty_call", "ok": empty_ok, "transport": copy.deepcopy(CAPTURE)})
    CAPTURE.clear()
    if not empty_ok:
        return False
    follow = messages + [parsed, {"role": "tool", "tool_call_id": calls[0]["id"], "name": "probe_echo",
        "content": json.dumps({"ok": True, "receipt": "SN-RECEIPT-20261130"})}]
    response, elapsed = call(PLAN["endpoint"], {"messages": follow, "tools": [tool], "tool_choice": "auto"}, {"max_tokens": 1024})
    message = response["choices"][0]["message"]
    receipt_ok = (message.get("content") or "").strip() == "SN-RECEIPT-20261130" and not message.get("tool_calls")
    append(output, {"probe": "tool_result_roundtrip", "ok": receipt_ok, "transport": copy.deepcopy(CAPTURE)})
    CAPTURE.clear()
    expected = {"table": {"heading": "Projects", "ordinal": 0}, "checked": True, "text": "café | $(literal)"}
    nested = {"type": "function", "function": {"name": "probe_values", "description": "Echo the requested structured values.",
        "parameters": {"type": "object", "properties": {"table": {"type": "object", "properties": {
            "heading": {"type": "string"}, "ordinal": {"type": "integer"}}, "required": ["heading", "ordinal"]},
            "checked": {"type": "boolean"}, "text": {"type": "string"}}, "required": ["table", "checked", "text"]}}}
    response, elapsed = call(PLAN["endpoint"], {"messages": [{"role": "user", "content": "Call probe_values with exactly " + json.dumps(expected, ensure_ascii=False)}],
        "tools": [nested], "tool_choice": "auto"}, {"max_tokens": 1024})
    calls = response["choices"][0]["message"].get("tool_calls") or []
    nested_ok = len(calls) == 1 and calls[0]["function"]["name"] == "probe_values" and json.loads(calls[0]["function"]["arguments"]) == expected
    append(output, {"probe": "nested_arguments", "ok": nested_ok, "transport": copy.deepcopy(CAPTURE)})
    CAPTURE.clear()
    response, elapsed = call(PLAN["endpoint"], {"messages": messages, "tools": [tool], "tool_choice": "auto"},
        {"chat_template_kwargs": {"enable_thinking": True}, "max_tokens": 2048})
    calls = response["choices"][0]["message"].get("tool_calls") or []
    append(output, {"probe": "thinking_on_informational", "ok": bool(calls), "transport": copy.deepcopy(CAPTURE)})
    CAPTURE.clear()
    return empty_ok and receipt_ok and nested_ok


def admit_recorded_protocol():
    reused = PLAN["protocol_reuse"]
    assert sha(reused["path"]) == reused["sha256"]
    records = {row["probe"]: row for row in map(json.loads, Path(reused["path"]).read_text().splitlines())}
    message = records["tool_result_roundtrip"]["transport"][0]["response"]["choices"][0]["message"]
    content = (message.get("content") or "").strip()
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        value = None
    receipt_ok = not message.get("tool_calls") and (content == "SN-RECEIPT-20261130" or value == {
        "ok": True, "receipt": "SN-RECEIPT-20261130"})
    accepted = records["empty_call"]["ok"] and records["nested_arguments"]["ok"] and receipt_ok
    return {"accepted": bool(accepted), "source": reused, "original_strict_receipt_pass": records["tool_result_roundtrip"]["ok"],
            "meaning": "Recognizes successful result transport despite whole-object echo; exact bare-field formatting remains failed."}


def main():
    global PLAN, JOURNAL
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["ceiling", "run"])
    parser.add_argument("--plan", type=Path, default=PLAN_PATH)
    args = parser.parse_args()
    PLAN = json.loads(args.plan.read_text())
    initial.BINARY = PLAN["binary"]
    armc.execute = checked_execute
    if args.mode == "ceiling":
        rows = cpu_ceiling()
        Path(PLAN["ceiling_file"]).write_text(json.dumps(rows, indent=2) + "\n")
        print("Ceiling:", len(rows), "/", len(rows))
        return
    for file, digest in PLAN["source_sha256"].items():
        assert sha(ROOT / file) == digest, file
    assert sha(PLAN["binary"]) == PLAN["binary_sha256"]
    for file, digest in PLAN.get("fixture_sha256", {}).items():
        assert sha(ROOT / file) == digest, file
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip(), "Commit plan before generation"
    output = Path(PLAN["results_dir"])
    assert not output.exists(), "Never overwrite a historical pool"
    output.mkdir()
    (output / "plan.json").write_bytes(args.plan.read_bytes())
    (output / "executor_commit.txt").write_text(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True))
    JOURNAL = output / "requests.jsonl"
    try:
        if PLAN.get("protocol_reuse"):
            admission = admit_recorded_protocol()
            (output / "protocol_admission.json").write_text(json.dumps(admission, indent=2) + "\n")
            protocol_ok = admission["accepted"]
        else:
            protocol_ok = protocol(output / "protocol.jsonl")
    except Exception as error:
        (output / "analysis.json").write_text(json.dumps({"stop": "Protocol exception", "error": repr(error), "model_support": "unverified"}, indent=2) + "\n")
        raise
    if not protocol_ok:
        (output / "analysis.json").write_text(json.dumps({"stop": "Protocol gate failed; no scored tasks", "model_support": "unverified"}, indent=2) + "\n")
        return
    armc.call = call
    rows = []
    stopped = None
    work = tasks()
    if PLAN.get("order_mode") == "blocked":
        work = [(family, task, ["incise"]) for family, task in work] + [
            (family, task, ["direct"]) for family, task in work if family != "tables_read"]
    else:
        work = [(family, task, ["incise"] if family == "tables_read" else (
            ["direct", "incise"] if index % 2 == 0 else ["incise", "direct"]))
            for index, (family, task) in enumerate(work)]
    for family, task, arms in work:
        for arm in arms:
            CAPTURE.clear()
            VALIDATIONS.clear()
            row = {"task_id": task["id"], "family": family, "arm": arm, "trial": PLAN["seed"], "started_at": now()}
            try:
                if arm == "incise":
                    row.update(armc.run_trial(PLAN["endpoint"], PLAN["binary"], task, "compose_5", PLAN["seed"], 1))
                    row["scheme"] = "compose_5"
                    outcome, detail = armc.grade_one(task, row, PLAN["binary"])
                    row["document_audit"] = initial.strict_edit(task, row)
                else:
                    response, elapsed = call(PLAN["endpoint"], runner.build_payload(task, "reasoning_off", PLAN["seed"]))
                    row.update(runner.record(response, elapsed))
                    outcome, detail = grade.grade_one(task, row)
                    row["all_calls_audit"] = direct_audit(task, row)
                row.update(outcome=outcome, detail=detail)
            except Exception as error:
                row.update(outcome="transport_or_harness_error", error=repr(error))
                stopped = repr(error)
            row["transport"] = copy.deepcopy(CAPTURE)
            row["post_mutation_checks"] = copy.deepcopy(VALIDATIONS)
            rows.append(row)
            append(output / "raw.jsonl", row)
            print(f"{len(rows):2}/90 {arm:6} {task['id']:30} {row['outcome']:22} {row.get('elapsed_s', 0):6}s", flush=True)
            if stopped:
                break
        if stopped:
            break
    summary = {"completed": len(rows), "planned": 90, "stop": stopped, "arms": {}}
    for arm in ["direct", "incise"]:
        chosen = [row for row in rows if row["arm"] == arm]
        summary["arms"][arm] = {"attempts": len(chosen), "outcomes": dict(Counter(row["outcome"] for row in chosen)),
            "families": {family: dict(Counter(row["outcome"] for row in chosen if row["family"] == family)) for family in sorted({row["family"] for row in chosen})},
            "seconds": sum(row.get("elapsed_s", 0) for row in chosen),
            "completion_tokens": sum(row.get("completion_tokens", 0) or 0 for row in chosen),
            "truncated": [row["task_id"] for row in chosen if row.get("finish_reason") == "length"]}
    (output / "analysis.json").write_text(json.dumps(summary, indent=2) + "\n")
    assert not armc.HASH_MISMATCHES, armc.HASH_MISMATCHES
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
