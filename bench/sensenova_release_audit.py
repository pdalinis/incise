"""Postprocessing only: verify the fresh-seed SenseNova Pi release pool."""

from collections import Counter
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
    plan_file = ROOT / "bench/sensenova_loop_9b_q8_pi_release_v1_20261130_plan.json"
    plan = json.loads(plan_file.read_text())
    pool = Path(plan["results_dir"])
    destination = pool / "verification.json"
    assert not destination.exists(), "Preserve any existing verification"
    assert (pool / "plan.json").read_bytes() == plan_file.read_bytes()
    for file, expected in {**plan["source_sha256"], **plan["fixture_sha256"]}.items():
        assert sha(ROOT / file) == expected, file
    tasks = host.load_tasks()
    host.ROUTED_TABLE_TASKS |= {"get-ordinal-table"}
    rows = [json.loads(line) for line in (pool / "raw.jsonl").read_text().splitlines()]
    expected = plan["conditions"]["forced-safe-routed"]
    assert [row["raw"]["task_id"] for row in rows] == expected[:len(rows)]
    request_count = read_count = bound_count = 0
    cases = []
    for row in rows:
        raw = row["raw"]
        task = tasks[raw["task_id"]]
        before = host.read_text(ROOT / task["fixture"])
        after = raw["final_document"]
        outcome, detail = host.grade_row(task, raw, before, after)
        assert (outcome, detail) == (row["grade"]["outcome"], row["grade"]["detail"])
        assert sha(ROOT / task["fixture"]) == raw["initial_sha256"]
        assert hashlib.sha256(after.encode()).hexdigest() == raw["final_sha256"]
        assert not row["surface_errors"], row["surface_errors"]
        results = {result["tool_call_id"]: result for result in raw["tool_results"]}
        is_bound = lambda call: call["function"]["name"] not in {*host.STANDARD_TOOLS, "read"}
        bound = [call for call in raw["tool_calls"] if is_bound(call)
                 and call["id"] in results and not results[call["id"]].get("is_error")]
        assert len(bound) <= 1
        assert all(json.loads(call["function"]["arguments"]) == {} for call in bound)
        bound_count += len(bound)
        reads = [call for call in raw["tool_calls"] if call["function"]["name"] == "read"]
        for call in reads:
            if call["id"] in results and not results[call["id"]].get("is_error"):
                path = json.loads(call["function"]["arguments"])["path"]
                if not Path(path).is_absolute():
                    assert path.removeprefix("@") == task["fixture"], path
                else:
                    # Absolute reads must name the same private fixture as the actual call journal.
                    assert path.endswith("/fixtures/" + task["fixture"]), path
                read_count += 1
        completed = False
        for index, request in enumerate(raw["provider_requests"]):
            request_count += 1
            payload = request["payload"]
            for key, value in {"model": plan["model_definition"]["id"], "seed": plan["seed"],
                               "max_tokens": 4096, "temperature": 1.0, "top_p": 0.95,
                               "top_k": 0, "min_p": 0}.items():
                assert payload[key] == value, key
            assert payload["chat_template_kwargs"]["enable_thinking"] is False
            assert "reasoning_effort" not in payload
            assert sum(message["role"] == "system" for message in payload["messages"]) == 1
            system = payload["messages"][0]["content"]
            block = re.search(r"<tools>(.*?)</tools>", system, re.S)
            menu = [tool["function"]["name"] for tool in payload["tools"]]
            assert block and re.findall(r"^- (\w+):", block[1], re.M) == menu == request["tools"]
            assert "read" in menu
            owned = set(menu) - {"read"}
            assert (owned == set(host.STANDARD_TOOLS) or not owned
                    or (len(owned) == 1 and not owned & set(host.STANDARD_TOOLS)))
            assert (plan["completion_prompt_text"] in system) == completed
            if completed:
                assert menu == ["read"]
            if index < len(raw["turns"]):
                completed |= any(call["id"] in results and not results[call["id"]].get("is_error")
                                 and is_bound(call) for call in raw["turns"][index].get("tool_calls", []))
        cases.append({"task_id": task["id"], "family": raw["family"], "outcome": outcome,
                      "grade_reproduced": True, "clean_mechanical_completion": row["clean_mechanical_completion"],
                      "document_changed": before != after, "elapsed_s": raw["elapsed_s"],
                      "assistant_turns": raw["n_turns"], "worker_cap_flag": raw["capped"],
                      "last_provider_finish_reason": raw["turns"][-1]["finish_reason"] if raw["turns"] else None,
                      "successful_bound_calls": len(bound), "read_calls": len(reads),
                      "tool_errors": len(row["tool_errors"])})
    props = json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/props", timeout=8))
    assert {key: props[key] for key in plan["runtime_signature"]} == plan["runtime_signature"]
    slots = json.load(urllib.request.urlopen(plan["endpoint"].removesuffix("/v1") + "/slots", timeout=8))
    assert all(not slot["is_processing"] for slot in slots)
    checks = json.loads((pool / "post_mutation_checks.json").read_text())
    review = json.loads((pool / "completion_review.json").read_text())
    assert review["raw_sha256"] == sha(pool / "raw.jsonl")
    assert [case["task_id"] for case in review["cases"]] == [case["task_id"] for case in cases]
    resolved = sum(case["clean_mechanical_completion"] and verdict["pass"]
                   for case, verdict in zip(cases, review["cases"], strict=True))
    harmful = [case["task_id"] for case in cases if case["document_changed"] and case["outcome"] != "correct"]
    # Frozen read membership avoids relying on a host's family label spelling.
    reads_correct = sum(case["task_id"].startswith("get-") and case["outcome"] == "correct" for case in cases)
    gate = len(cases) == 48 and resolved >= 47 and reads_correct == 6 and not harmful
    report = {"model_requests": 0, "completed": len(cases), "planned": 48,
              "all_source_and_fixture_hashes_match": True, "runtime_signature_unchanged": True,
              "server_idle_after_pool": True, "provider_requests_verified": request_count,
              "successful_read_calls": read_count, "successful_bound_calls": bound_count,
              "post_mutation_check_statuses": dict(Counter(c["report"]["status"] for c in checks)),
              "outcomes": dict(Counter(c["outcome"] for c in cases)), "resolved_workflows": resolved,
              "incorrect_changed_documents": harmful, "table_reads_correct": reads_correct,
              "median_elapsed_s": statistics.median(c["elapsed_s"] for c in cases if c["elapsed_s"] is not None),
              "explicit_pi_release_gate": gate, "scope": "Exact-ID, thinking-off, guarded Pi plus fixture reader only",
              "cases": cases, "raw_sha256": sha(pool / "raw.jsonl"), "auditor_sha256": sha(__file__)}
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}, indent=2))


if __name__ == "__main__":
    main()
