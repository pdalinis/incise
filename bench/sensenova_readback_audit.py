"""Zero-inference verification of the fixed four-case SenseNova read-back pool."""

import hashlib
import json
from pathlib import Path
import re
import statistics
import urllib.request

import ornith_full as host

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    plan = json.loads((ROOT / "bench/sensenova_loop_9b_q8_pi_readback_v1_20261130_plan.json").read_text())
    pool = Path(plan["results_dir"])
    destination = pool / "verification.json"
    assert not destination.exists(), "Preserve the existing audit"
    for name, expected in {**plan["source_sha256"], **plan["fixture_sha256"]}.items():
        assert sha(ROOT / name) == expected, name
    tasks = host.load_tasks()
    rows = [json.loads(line) for line in (pool / "raw.jsonl").read_text().splitlines()]
    expected = next(iter(plan["conditions"].values()))
    assert [row["raw"]["task_id"] for row in rows] == expected
    requests = reads = 0
    cases = []
    for row in rows:
        raw = row["raw"]
        task = tasks[raw["task_id"]]
        before = host.read_text(ROOT / task["fixture"])
        after = raw["final_document"]
        assert host.grade_row(task, raw, before, after) == (row["grade"]["outcome"], row["grade"]["detail"])
        assert sha(ROOT / task["fixture"]) == raw["initial_sha256"]
        assert hashlib.sha256(after.encode()).hexdigest() == raw["final_sha256"]
        assert row["grade"]["outcome"] == "correct" and row["clean_mechanical_completion"]
        assert not row["surface_errors"] and not row["tool_errors"] and not raw["error"]
        assert raw["turns"][-1]["finish_reason"] == "stop"
        # The existing worker sets capped on turn_end at the exact budget,
        # including when that last provider response already finished with stop.
        assert not raw["capped"] or raw["n_turns"] == plan["turn_cap"]
        results = {result["tool_call_id"]: result for result in raw["tool_results"]}
        edits = [call for call in raw["tool_calls"] if call["function"]["name"] != "read"]
        assert len(edits) == 1 and json.loads(edits[0]["function"]["arguments"]) == {}
        assert not results[edits[0]["id"]].get("is_error")
        for call in raw["tool_calls"]:
            if call["function"]["name"] == "read":
                path = json.loads(call["function"]["arguments"])["path"]
                assert path == task["fixture"], path
                reads += 1
        completed = False
        for request, turn in zip(raw["provider_requests"], raw["turns"], strict=True):
            requests += 1
            payload = request["payload"]
            for key, value in {"model": "sensenova-loop-9b-q8", "seed": 2, "max_tokens": 4096,
                               "temperature": 1.0, "top_p": 0.95, "top_k": 0, "min_p": 0}.items():
                assert payload[key] == value, key
            assert payload["chat_template_kwargs"]["enable_thinking"] is False
            assert "reasoning_effort" not in payload
            assert sum(message["role"] == "system" for message in payload["messages"]) == 1
            system = payload["messages"][0]["content"]
            block = re.search(r"<tools>(.*?)</tools>", system, re.S)
            menu = [tool["function"]["name"] for tool in payload["tools"]]
            assert re.findall(r"^- (\w+):", block[1], re.M) == menu == request["tools"]
            assert "read" in menu and not set(menu) & set(host.STANDARD_TOOLS)
            assert (plan["completion_prompt_text"] in system) == completed
            assert set(menu) == ({"read"} if completed else {edits[0]["function"]["name"], "read"})
            completed |= any(call["id"] == edits[0]["id"] for call in turn.get("tool_calls", []))
        assert completed
        cases.append({"task_id": task["id"], "grade_reproduced": True, "elapsed_s": raw["elapsed_s"],
                      "assistant_turns": raw["n_turns"], "read_calls": row["read_calls"], "tool_errors": 0,
                      "worker_cap_flag": raw["capped"], "last_provider_finish_reason": "stop"})
    checks = json.loads((pool / "post_mutation_checks.json").read_text())
    assert len(checks) == 4
    assert all(check["report"]["status"] == "clean" for check in checks)
    props = json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/props"))
    assert {key: props[key] for key in plan["runtime_signature"]} == plan["runtime_signature"]
    slots = json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/slots"))
    assert all(not slot["is_processing"] for slot in slots)
    report = {"model_requests": 0, "cases": cases, "provider_requests_verified": requests,
              "real_read_calls": reads, "post_mutation_checks_clean": 4,
              "all_source_and_fixture_hashes_match": True, "runtime_signature_unchanged": True,
              "server_idle_after_pool": True, "median_elapsed_s": statistics.median(c["elapsed_s"] for c in cases),
              "raw_sha256": sha(pool / "raw.jsonl"), "auditor_sha256": sha(__file__)}
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
