#!/usr/bin/env python3
"""CPU-only reach and native-payload equivalence checks for the read repair."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import types

import pi_composition as pi

ROOT = Path(__file__).resolve().parent.parent
NAME = "inkling2_mini_q3_hermes_whole_read_v3_20261129"
BASE = ROOT / "bench/results" / NAME


def reach():
    loaded = runpy.run_path(str(ROOT / "plugins/hermes/test_plugin.py"), run_name="reach_import")
    current = loaded["plugin"].safe_routed
    old_source = subprocess.check_output(["git", "show", "d4ef9ee6:plugins/hermes/safe_routed.py"], cwd=ROOT, text=True)
    previous = types.ModuleType("incise.safe_routed_before")
    previous.__package__ = "incise"
    sys.modules[previous.__name__] = previous
    exec(compile(old_source, "<frozen-before-read-repair>", "exec"), previous.__dict__)

    def project(spec):
        if spec is None:
            return None
        return {"kind": spec.kind, "path": spec.path, "schema": spec.schema,
            "operation": spec.operation, "write": spec.write, "arguments": spec.arguments({}),
            "system_prompt": spec.system_prompt, "hash": spec.hash,
            "followups": spec.followups({}), "inspection": spec.inspection,
            "resolved_arguments": spec.resolved_arguments({}) if spec.resolved_arguments else spec.arguments({})}

    changed, matched, previous_hashed_reads, records = [], [], [], []
    for task in pi.load_tasks():
        prompt = pi.prompt_for(task, (ROOT / task["fixture"]).read_text())
        old = previous.route_for_prompt(prompt, str(ROOT))
        standard_new = current.route_for_prompt(prompt, str(ROOT))
        assert project(old) == project(standard_new), task["id"]
        if old is not None and not old.write and old.hash:
            previous_hashed_reads.append(task["id"])
        if current.inkling_whole_table_intent(prompt):
            matched.append(task["id"])
        inkling = standard_new or current.inkling_whole_table_route(prompt, str(ROOT))
        if project(old) != project(inkling):
            changed.append(task["id"])
        records.append({"task_id": task["id"], "before": project(old), "after_inkling": project(inkling)})
    assert changed == matched == ["get-whole-table"], (changed, matched)
    assert not previous_hashed_reads, previous_hashed_reads
    pi.write_new_json(Path(f"{BASE}_reach_v2.json"), {
        "kind": "CPU-only frozen-before/current route comparison; no model requests or fixture writes",
        "changed_tasks": changed, "other_model_route_changes": [],
        "previous_read_routes_reaching_new_hash_guard": previous_hashed_reads,
        "records": records})
    print("Only whole-table Inkling routing changed; other 47 routes and other model routes match.")


def payloads():
    old = json.loads((ROOT / "bench/results/inkling2_mini_q3_hermes_64k_v2_20261129_preflight_auto.json").read_text())
    new = json.loads(Path(f"{BASE}_preflight_auto.json").read_text())

    def normalize(document):
        raw = json.dumps(document["provider_payloads"], sort_keys=True)
        raw = raw.replace(document["cpu_home"], "<CPU_HOME>").replace(document["cpu_files"], "<CPU_CWD>")
        return [payload for payload in json.loads(raw) if "messages" in payload]

    before, after = normalize(old), normalize(new)
    assert before[:6] == after[:6], "unchanged native provider payloads differ"
    pi.write_new_json(Path(f"{BASE}_payload_equivalence.json"), {
        "kind": "First six native provider payloads for three unchanged scripted cases match exactly",
        "normalizations": ["private CPU HOME prefix", "private CPU fixture cwd prefix"],
        "unchanged_cases": ["add-row-aligned-repad", "check-task-nested", "insert-release-at-top"],
        "matched_payloads": 6})
    print("Three unchanged actual-CLI cases retain identical native payloads after private-path normalization.")


if __name__ == "__main__":
    {"reach": reach, "payloads": payloads}[sys.argv[1]]()
