"""Retrospective, zero-inference verification of the closed SenseNova first pass."""

from collections import Counter
import copy
import json
import math
from pathlib import Path
import statistics

import sensenova_firstpass as experiment

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "bench/results/sensenova_loop_9b_q8_firstpass_v2_20261130"


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def main():
    plan = json.loads((POOL / "plan.json").read_text())
    summary = json.loads((POOL / "analysis.json").read_text())
    assert summary["completed"] == 90 and summary["stop"] is None
    target = POOL / "verification.json"
    assert not target.exists(), "Retain previous verification artifacts"
    experiment.PLAN = plan
    experiment.initial.BINARY = plan["binary"]
    experiment.armc.execute = experiment.checked_execute
    for field in ("source_sha256", "fixture_sha256"):
        for file, value in plan[field].items():
            assert experiment.sha(ROOT / file) == value, file
    assert experiment.sha(plan["binary"]) == plan["binary_sha256"]
    tasks = {task["id"]: task for _, task in experiment.tasks()}
    rows = read_rows(POOL / "raw.jsonl")
    requests = read_rows(POOL / "requests.jsonl")
    assert requests == [entry for row in rows for entry in row["transport"]]
    assert len(rows) == len(requests) == 90
    assert len({(row["arm"], row["task_id"]) for row in rows}) == 90
    observed_slots = 0
    expected = {"seed": 0, "temperature": 1.0, "top_k": 0, "top_p": .95,
                "min_p": 0., "repeat_penalty": 1., "max_tokens": 4096}
    for entry in requests:
        payload = entry["request"]
        assert payload["model"] == plan["model"]
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert "reasoning_effort" not in payload
        assert payload["stream"] is False
        for key, value in expected.items():
            assert payload[key] == value, key
        assert not entry.get("error")
        assert entry["response"]["model"] == plan["model"]
        assert not entry["slot_observation_errors"]
        assert entry["slots"], "No applied sampler observation"
        for slot in entry["slots"]:
            observed_slots += 1
            for key, value in expected.items():
                assert math.isclose(slot["params"][key], value, rel_tol=1e-6), key
            assert slot["n_ctx"] == 131072
    for row in rows:
        task = tasks[row["task_id"]]
        if row["arm"] == "incise":
            outcome, detail = experiment.armc.grade_one(task, copy.deepcopy(row), plan["binary"])
            assert (outcome, detail) == (row["outcome"], row["detail"]), row["task_id"]
            assert experiment.initial.strict_edit(task, row) == row["document_audit"]
        else:
            assert experiment.grade.grade_one(task, row) == (row["outcome"], row["detail"])
            assert experiment.direct_audit(task, row) == row["all_calls_audit"]
    assert not experiment.armc.HASH_MISMATCHES, experiment.armc.HASH_MISMATCHES
    incise = [r for r in rows if r["arm"] == "incise" and r["family"] != "tables_read"]
    direct = [r for r in rows if r["arm"] == "direct"]
    result = {
        "scope": "Retrospective verification, zero new model requests; recorded grades and frozen oracle unchanged",
        "audit_source_sha256": experiment.sha(Path(__file__)),
        "verified_rows": len(rows), "verified_requests": len(requests),
        "applied_sampler_observations": observed_slots,
        "all_grades_and_final_document_audits_reproduced": True,
        "post_mutation_replay_checks": len(experiment.VALIDATIONS),
        "comparable_edits": {
            "incise": dict(Counter(r["outcome"] for r in incise)),
            "direct_first_patch": dict(Counter(r["outcome"] for r in direct)),
            "direct_all_patches": dict(Counter(r["all_calls_audit"]["outcome"] for r in direct)),
        },
        "direct_audit_disagreements": [r["task_id"] for r in direct if r["outcome"] != r["all_calls_audit"]["outcome"]],
        "incorrect_changed_incise_documents": [r["task_id"] for r in incise if r["document_audit"]["changed"] and r["document_audit"]["outcome"] != "correct"],
        "timings": {},
        "pool_file_sha256": {p.name: experiment.sha(p) for p in sorted(POOL.iterdir()) if p.is_file()},
    }
    for arm in ("incise", "direct"):
        chosen = [r for r in rows if r["arm"] == arm]
        decode = [r["transport"][0]["response"].get("timings", {}).get("predicted_per_second") for r in chosen]
        result["timings"][arm] = {
            "requests": len(chosen), "median_seconds": statistics.median(r["elapsed_s"] for r in chosen),
            "max_seconds": max(r["elapsed_s"] for r in chosen),
            "median_server_decode_tokens_per_second": statistics.median(v for v in decode if v),
            "caveat": "Blocked order, varying cache reuse and CPU preflight overlap; descriptive only",
        }
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
