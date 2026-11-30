"""Zero-inference replay and secondary UX audit of the closed native Pi pool."""

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics

import ornith_full as host
from grade import check_result

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "bench/results/sensenova_loop_9b_q8_pi_full_v1_20261130"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def main():
    summary = json.loads((POOL / "analysis.json").read_text())
    plan = json.loads((POOL / "plan.json").read_text())
    target = POOL / "verification.json"
    assert not target.exists(), "Never replace a prior audit"
    for file, value in plan["source_sha256"].items():
        assert sha(ROOT / file) == value, file
    data = rows(POOL / "raw.jsonl")
    assert len(data) == summary["completed"]
    assert len({(x["raw"]["condition"], x["raw"]["task_id"]) for x in data}) == len(data)
    tasks = host.load_tasks()
    host.ROUTED_TABLE_TASKS |= {"get-ordinal-table"}
    latch_errors = []
    for record in data:
        raw, recorded = record["raw"], record["grade"]
        task = tasks[raw["task_id"]]
        before = host.read_text(ROOT / task["fixture"])
        after = raw["final_document"]
        assert hashlib.sha256(before.encode()).hexdigest() == raw["initial_sha256"]
        assert hashlib.sha256(after.encode()).hexdigest() == raw["final_sha256"]
        assert host.grade_row(task, raw, before, after) == (recorded["outcome"], recorded["detail"])
        if before != after:
            assert check_result(task, before, after, None) == (recorded["document_outcome"], recorded["document_detail"])
        requests = raw.get("provider_requests", [])
        for request in requests:
            payload = request["payload"]
            assert payload["model"] == plan["model_definition"]["id"]
            assert payload["seed"] == 1 and payload["max_tokens"] == 4096
            assert payload["chat_template_kwargs"] == {"enable_thinking": False}
            assert "reasoning_effort" not in payload
            for key in ("temperature", "top_p", "top_k", "min_p", "repeat_penalty", "presence_penalty"):
                assert payload[key] == plan["model_definition"]["samplingParams"][key]
            assert request["tools"] == [tool["function"]["name"] for tool in (payload.get("tools") or [])]
            assert sorted(request["active_tools"]) == sorted(request["tools"])
        successful = {result["tool_call_id"] for result in raw["tool_results"] if not result["is_error"]}
        for index, turn in enumerate(raw["turns"]):
            bound = [call for call in turn["tool_calls"] if call["id"] in successful
                     and call["function"]["name"] not in host.STANDARD_TOOLS]
            if bound:
                assert all(json.loads(call["function"]["arguments"]) == {} for call in bound)
                if any(request["tools"] for request in requests[index + 1:]):
                    latch_errors.append((raw["condition"], raw["task_id"]))
    guarded = [x for x in data if x["raw"]["condition"] == "forced-safe-routed"]
    initial = rows(ROOT / "bench/results/sensenova_loop_9b_q8_firstpass_v2_20261130/raw.jsonl")
    initial_failures = {x["task_id"] for x in initial if x["arm"] == "incise"
                        and x["family"] != "tables_read" and x["outcome"] != "correct"}
    repaired = {x["raw"]["task_id"] for x in guarded if x["workflow"]} & initial_failures
    wrong_changed = [x["raw"]["task_id"] for x in guarded if x["grade"]["document_outcome"] not in (None, "correct")]
    surface_errors = [x["raw"]["task_id"] for x in guarded if x["surface_errors"]]
    markup = [x["raw"]["task_id"] for x in guarded if any(
        token in x["raw"]["final_content"] for token in ("<tool_call", "<function="))]
    successes = sum(x["workflow"] for x in guarded)
    created = getattr((POOL / "plan.json").stat(), "st_birthtime", None)
    result = {
        "scope": "Retrospective zero-inference grade replay and exact provider/latch audit; raw final-tool-markup count is an additional non-gating UX diagnostic",
        "operator_interruption": summary.get("operator_interruption"),
        "audit_source_sha256": sha(__file__), "verified_sessions": len(data),
        "timestamps": {
            "audit_utc": datetime.now(timezone.utc).isoformat(),
            "run_plan_created_utc": datetime.fromtimestamp(created, timezone.utc).isoformat() if created is not None else None,
            "analysis_written_utc": datetime.fromtimestamp((POOL / "analysis.json").stat().st_mtime, timezone.utc).isoformat(),
            "source": "Original local file birthtime/mtime saved retrospectively; individual session times were not journaled",
        },
        "captured_provider_requests": sum(len(x["raw"]["provider_requests"]) for x in data),
        "guarded_sessions": len(guarded), "guarded_workflows": successes,
        "guarded_family_outcomes": {family: dict(Counter(x["grade"]["outcome"] for x in guarded if x["raw"]["family"] == family))
                                    for family in sorted({x["raw"]["family"] for x in guarded})},
        "initially_failing_edits": sorted(initial_failures), "repaired_initially_failing_edits": sorted(repaired),
        "incorrect_changed_documents": wrong_changed, "surface_errors": surface_errors,
        "post_success_latch_errors": latch_errors, "final_unexecuted_tool_markup": markup,
        "preregistered_candidate_gate_passed": None if len(guarded) != 48 else (
            successes >= 47 and not wrong_changed and not surface_errors and not latch_errors and repaired == initial_failures),
        "guarded_median_seconds": statistics.median(x["raw"]["elapsed_s"] for x in guarded if x["raw"]["elapsed_s"] is not None),
        "guarded_max_seconds": max(x["raw"]["elapsed_s"] or 0 for x in guarded),
        "pool_file_sha256": {p.name: sha(p) for p in sorted(POOL.iterdir()) if p.is_file()},
    }
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
