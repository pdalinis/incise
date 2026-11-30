"""Three prospective thinking-on controls; reuse the exact retained off requests."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess

import sensenova_firstpass as experiment

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "bench/sensenova_loop_9b_q8_thinking_screen_v1_20261130_plan.json"


def main():
    plan = json.loads(PLAN.read_text())
    for file, digest in plan["source_sha256"].items():
        assert experiment.sha(ROOT / file) == digest, file
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip()
    source = Path(plan["off_pool"])
    initial = json.loads((source.parent / "analysis.json").read_text())
    assert initial["completed"] == 90 and initial["stop"] is None
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    controls = {row["task_id"]: row for row in rows if row["arm"] == "incise"}
    output = Path(plan["results_dir"])
    assert not output.exists()
    output.mkdir()
    (output / "plan.json").write_bytes(PLAN.read_bytes())
    (output / "executor_commit.txt").write_text(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True))
    experiment.PLAN = plan
    experiment.JOURNAL = output / "requests.jsonl"
    experiment.initial.BINARY = plan["binary"]
    experiment.armc.execute = experiment.checked_execute
    experiment.armc.call = experiment.call
    tasks = {task["id"]: task for _, task in experiment.tasks()}
    results = []
    for name, digest in plan["off_row_sha256"].items():
        control = controls[name]
        assert hashlib.sha256(json.dumps(control, sort_keys=True).encode()).hexdigest() == digest
        expected = copy.deepcopy(control["transport"][0]["request"])
        expected["chat_template_kwargs"] = {"enable_thinking": True}
        experiment.CAPTURE.clear()
        experiment.VALIDATIONS.clear()
        try:
            row = experiment.armc.run_trial(plan["endpoint"], plan["binary"], tasks[name], "compose_5", 0, 1)
            outcome, detail = experiment.armc.grade_one(tasks[name], row, plan["binary"])
            row.update(task_id=name, outcome=outcome, detail=detail,
                       document_audit=experiment.initial.strict_edit(tasks[name], row))
        except Exception as error:
            row = {"task_id": name, "outcome": "transport_or_harness_error", "error": repr(error)}
        row["transport"] = copy.deepcopy(experiment.CAPTURE)
        row["post_mutation_checks"] = copy.deepcopy(experiment.VALIDATIONS)
        if row["transport"]:
            assert row["transport"][0]["request"] == expected, "A field besides thinking changed"
        results.append(row)
        experiment.append(output / "raw.jsonl", row)
        print(name, row["outcome"], row.get("elapsed_s"), flush=True)
        if row.get("error"):
            break
    summary = {"completed": len(results), "planned": 3,
               "rows": [{"task_id": row["task_id"], "off": controls[row["task_id"]]["outcome"],
                         "on": row["outcome"], "seconds": row.get("elapsed_s"),
                         "tokens": row.get("completion_tokens")} for row in results],
               "scope": "Selected failure diagnostic; no general thinking or model support claim"}
    (output / "analysis.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
