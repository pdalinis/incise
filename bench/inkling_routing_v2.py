#!/usr/bin/env python3
"""Correct the historical Pi harness allowlist; retain the valid v1 control."""
from pathlib import Path

import inkling_routing as base

base.NAME = "inkling2_mini_q3_routing_v2_20261129"
base.BASE = base.ROOT / "bench/results" / base.NAME
base.PLAN_PATH = base.ROOT / "bench" / f"{base.NAME}_plan.json"
base.CONTROL_REFERENCE = (
    Path(str(base.ROOT / "bench/results/inkling2_mini_q3_routing_v1_20261129_targeted_standard") + ".jsonl"),
    Path(str(base.ROOT / "bench/results/inkling2_mini_q3_routing_v1_20261129_targeted_standard") + "_graded.jsonl"),
)
base.host.ALL_TOOLS = base.host.ALL_TOOLS + [
    "section_delete_target", "table_add_row_target", "table_delete_row_target", "table_update_cell_target",
]

if __name__ == "__main__":
    base.main()
