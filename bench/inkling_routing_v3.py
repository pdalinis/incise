#!/usr/bin/env python3
"""Qualify Inkling's structured Pi prompt framing, retaining the valid control."""
import inkling_routing_v2 as prior

base = prior.base
base.NAME = "inkling2_mini_q3_prompt_v3_20261129"
base.BASE = base.ROOT / "bench/results" / base.NAME
base.PLAN_PATH = base.ROOT / "bench" / f"{base.NAME}_plan.json"

if __name__ == "__main__":
    base.main()
