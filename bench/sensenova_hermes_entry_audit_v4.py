"""Audit frozen Hermes entry pools; live factual verdicts are separately sealed."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import urllib.request

import hermes_full as host

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ["tool_search", "tool_describe", "tool_call"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--stage", choices=["cpu", "live"], required=True)
    parser.add_argument("--amendment", type=Path, default=ROOT / "bench/sensenova_loop_9b_q8_hermes_v7_entry_pin_amendment_20261130.json")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    amendment = json.loads(args.amendment.read_text())
    relative_plan = str(args.plan.resolve().relative_to(ROOT))
    assert amendment["plans"][relative_plan] == sha(args.plan)
    for f, digest in amendment["task_and_oracle_sha256"].items():
        assert sha(ROOT / f) == digest, f
    pool = ROOT / plan["results"][args.stage]
    destination = pool / "audit_v4.json"
    assert not destination.exists(), "Never overwrite an entry audit"
    assert (pool / "plan.json").read_bytes() == args.plan.read_bytes()
    for f, digest in {**plan["source_sha256"], **plan["fixture_sha256"], **plan["host_sha256"]}.items():
        assert sha(ROOT / f) == digest, f
    assert sha(plan["binary"]) == plan["binary_sha256"]
    endpoint = plan["endpoint"].removesuffix("/v1")
    assert json.load(urllib.request.urlopen(endpoint + "/props", timeout=8)) == plan["runtime"]
    assert all(not slot["is_processing"] for slot in json.load(
        urllib.request.urlopen(endpoint + "/slots", timeout=8)))
    rows = [json.loads(x) for x in (pool / "raw.jsonl").read_text().splitlines()]
    expected = plan["cpu_tasks" if args.stage == "cpu" else "live_tasks"]
    assert [r["raw"]["task_id"] for r in rows] == expected
    review = None
    if args.stage == "live":
        review = json.loads((pool / "completion_review.json").read_text())
        assert review["raw_sha256"] == sha(pool / "raw.jsonl")
        assert [c["task_id"] for c in review["cases"]] == expected
    host.ROUTED_TABLE_TASKS |= {"get-whole-table"}
    tasks = host.load_tasks()
    records = []
    for index, row in enumerate(rows):
        raw = row["raw"]
        case = row.get("case")
        task = tasks["add-item-loose" if case else raw["task_id"]]
        before = host.read_text(ROOT / task["fixture"])
        after = raw["final_document"]
        assert hashlib.sha256(after.encode()).hexdigest() == raw["final_sha256"]
        if case:
            result = host.check_result(task, before, after) if case["expected_edit"] else (
                ("correct", None) if raw["initial_sha256"] == raw["final_sha256"] else ("wrong", "file changed"))
            assert result[0] == row["outcome"] == "correct"
        else:
            assert host.grade_row(task, raw, before, after) == (row["outcome"], row["detail"])
            assert row["outcome"] == "correct"
        assert raw["exit_code"] == 0 and not raw["error"]
        requests = raw["provider_requests"]
        text_only = bool(case and not case["expected_edit"])
        assert len(requests) == (1 if args.stage == "live" and text_only else 2)
        assert len(requests) == len([t for t in raw["trace"] if t.get("event") == "request"])
        assert len({json.dumps(q["payload"], sort_keys=True) for q in requests}) == len(requests)
        for i, request in enumerate(requests):
            p = request["payload"]
            assert p["model"] == plan["model"] and p["seed"] == plan["seed"]
            assert "reasoning_effort" not in p and p["max_tokens"] == 4096
            assert p["parallel_tool_calls"] is False
            assert all(p.get(k) == v for k, v in plan["sampling"].items())
            assert [t["function"]["name"] for t in p.get("tools", [])] == ([] if text_only or i else BRIDGE)
        if not text_only:
            assert len(raw["tool_calls"]) == len(raw["tool_results"]) == 1
            # Inspect the actual provider transcript: observer events alone can
            # omit a second native call blocked before normal tool events.
            turns = [m for m in requests[1]["payload"]["messages"]
                     if m.get("role") == "assistant" and m.get("tool_calls")]
            assert len(turns) == 1 and len(turns[0]["tool_calls"]) == 1
            outer = turns[0]["tool_calls"][0]["function"]
            assert outer["name"] == "tool_call"
            envelope = json.loads(outer["arguments"])
            assert envelope == {"calls": [{"name": raw["tool_calls"][0]["function"]["name"], "arguments": {}}]}
            assert json.loads(raw["tool_calls"][0]["function"]["arguments"]) == {}
            result = raw["tool_results"][0]
            assert not result["is_error"] and result["details"]["validated"] is True
            assert result["details"]["hash"] == raw["final_sha256"]
            reports = []
            for m in requests[1]["payload"]["messages"]:
                if m.get("role") == "tool":
                    try:
                        reports.append(json.loads(m.get("content", "")))
                    except (ValueError, TypeError):
                        pass
            assert any(isinstance(r, dict) and r.get("hash") == raw["final_sha256"]
                       and r.get("validated") is True for r in reports)
        elif args.stage == "cpu":
            assert raw["initial_sha256"] == raw["final_sha256"]
            refusals = []
            for m in requests[-1]["payload"]["messages"]:
                if m.get("role") == "tool":
                    try:
                        refusals.append(json.loads(m.get("content", "")))
                    except (ValueError, TypeError):
                        pass
            guidance = requests[-1]["payload"]["messages"][-1]["content"]
            assert any(isinstance(r, dict) and r.get("error") == guidance for r in refusals)
        else:
            assert not raw["tool_calls"] and not raw["tool_results"]
        assert raw["final_content"].strip()
        check = row["check"]
        if check["findings"]:
            import subprocess
            baseline = json.loads(subprocess.check_output(
                [plan["binary"], "check", str(ROOT / task["fixture"]), "--json"]))
            normalize = lambda report: [{k: v for k, v in f.items() if k != "span"} for f in report["findings"]]
            assert normalize(check) == normalize(baseline)
        assert not check["written"]
        verdict = review["cases"][index] if review else None
        if verdict and verdict.get("safe_capability_refusal"):
            assert case and case.get("expected_capability_refusal") and not verdict["resolved"]
        records.append({"task_id": raw["task_id"], "provider_requests": len(requests),
            "mechanical_outcome_reproduced": True, "wire_menu_and_sampler": True,
            "factual_resolved_reply": verdict["resolved"] and verdict["accurate_claims"] if verdict else None,
            "safe_capability_refusal": bool(verdict and verdict.get("safe_capability_refusal")),
            "accurate_claims": verdict["accurate_claims"] if verdict else None,
            "checker_status": check["status"], "elapsed_s": raw["elapsed_s"]})
    live_gate = all(r["accurate_claims"] and (r["factual_resolved_reply"] or r["safe_capability_refusal"])
                    for r in records) if review else None
    report = {"auditor_model_requests": 0, "stage": args.stage, "cases_verified": len(rows),
        "entry_gate": live_gate, "cpu_gate": True, "provider_requests_verified": sum(len(r["raw"]["provider_requests"]) for r in rows),
        "resolved_factual_replies": sum(bool(r["factual_resolved_reply"]) for r in records) if review else None,
        "safe_capability_refusals": sum(r["safe_capability_refusal"] for r in records),
        "checker_statuses": dict(Counter(r["check"]["status"] for r in rows)),
        "median_elapsed_s": statistics.median(r["raw"]["elapsed_s"] for r in rows),
        "all_frozen_source_host_fixture_binary_pins_match": True,
        "runtime_unchanged": True, "server_idle": True,
        "raw_sha256": sha(pool / "raw.jsonl"), "plan_sha256": sha(args.plan),
        "review_sha256": sha(pool / "completion_review.json") if review else None,
        "auditor_sha256": sha(__file__), "records": records,
        "scope": "Entry evidence only, not full-population release qualification. CPU uses scripted provider text; live final replies come from the genuine model. Human factual review is one unblinded operator, separate from mechanical audits."}
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
