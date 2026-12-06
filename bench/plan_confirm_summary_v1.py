#!/usr/bin/env python3
"""Endpoints for the preregistered plan-profile confirmatory run (bench/PLAN_CONFIRM_V1.md)."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def mcnemar(b, c):
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def main(out):
    out = Path(out)
    rows = [json.loads(l) for l in open(out / "trials.jsonl")]
    transport = [r for r in rows if "transport_error" in r]
    scored = [r for r in rows if "transport_error" not in r]
    total = len(rows)
    summary = {"trials": total, "transport_errors": len(transport),
               "valid": not total or len(transport) / total <= 0.05, "arms": {}}
    for arm in sorted({r["arm"] for r in scored}):
        rs = [r for r in scored if r["arm"] == arm]
        k = sum(r["pass"] for r in rs)
        p, lo, hi = wilson(k, len(rs))
        fam = defaultdict(lambda: [0, 0, 0])
        for r in rs:
            fam[r["family"]][0] += r["pass"]
            fam[r["family"]][1] += 1
            fam[r["family"]][2] += bool(r.get("incorrect_changed"))
        summary["arms"][arm] = {
            "pass": k, "n": len(rs), "rate": round(p, 4), "ci95": [round(lo, 4), round(hi, 4)],
            "incorrect_changed": sum(bool(r.get("incorrect_changed")) for r in rs),
            "per_family": {f: {"pass": a, "n": n, "incorrect_changed": w} for f, (a, n, w) in sorted(fam.items())},
            "mean_seconds": round(sum(r.get("seconds") or 0 for r in rs) / len(rs), 2),
            "mean_turns": round(sum(r.get("turns") or 0 for r in rs) / len(rs), 2),
            "mean_completion_tokens": round(sum(r.get("completion_tokens") or 0 for r in rs) / len(rs), 1),
        }
    if {"plan", "standard"} <= set(summary["arms"]):
        pair = defaultdict(dict)
        for r in scored:
            pair[(r["id"], r["seed"])][r["arm"]] = r
        both = [v for v in pair.values() if len(v) == 2]
        b = sum(1 for v in both if v["standard"]["pass"] and not v["plan"]["pass"])
        c = sum(1 for v in both if v["plan"]["pass"] and not v["standard"]["pass"])
        summary["paired"] = {"pairs": len(both), "plan_only": c, "standard_only": b, "mcnemar_p": round(mcnemar(b, c), 4)}
    plan = summary["arms"].get("plan")
    if plan:
        summary["primary"] = {
            "plan_rate_at_least_95": plan["rate"] >= 0.95,
            "plan_zero_incorrect_documents": plan["incorrect_changed"] == 0,
            "supported": summary["valid"] and plan["rate"] >= 0.95 and plan["incorrect_changed"] == 0,
        }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
