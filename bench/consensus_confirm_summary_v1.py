#!/usr/bin/env python3
"""Endpoints for the preregistered consensus-profile run (bench/CONSENSUS_CONFIRM_V1.md).

Headless runs never ask the user, so every saved change is an automatic save.
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def main(out, cases_path):
    out = Path(out)
    cases = {c["id"]: c for c in json.loads(Path(cases_path).read_text())["cases"]}
    rows = [json.loads(l) for l in open(out / "trials.jsonl")]
    transport = [r for r in rows if "transport_error" in r]
    scored = [r for r in rows if "transport_error" not in r and r["arm"] == "consensus"]
    edit = [r for r in scored if cases[r["id"]]["expected_operations"]]
    policy = [r for r in scored if not cases[r["id"]]["expected_operations"]]
    saved = [r for r in scored if r["changed"]]
    incorrect_saved = [r for r in saved if not r["pass"]]
    auto = [r for r in edit if r["changed"]]
    escalated = [r for r in edit if r.get("route") == "escalated"]
    offered_correct = sum(1 for r in escalated
                          if any(c.get("hash") == cases[r["id"]]["expected_sha256"] for c in r.get("candidates") or []))
    p_prec, lo_prec, hi_prec = wilson(sum(r["pass"] for r in auto), len(auto))
    p_cov, lo_cov, hi_cov = wilson(len(auto), len(edit))
    fam = defaultdict(Counter)
    for r in edit:
        fam[r["family"]]["trials"] += 1
        fam[r["family"]]["auto_saved"] += r["changed"]
        fam[r["family"]]["auto_correct"] += r["changed"] and r["pass"]
        fam[r["family"]]["incorrect_saved"] += r["changed"] and not r["pass"]
    summary = {
        "trials": len(rows), "transport_errors": len(transport),
        "valid": not rows or len(transport) / len(rows) <= 0.05,
        "incorrect_documents_saved": len(incorrect_saved),
        "incorrect_saved_trials": [(r["id"], r["seed"], r.get("route")) for r in incorrect_saved],
        "edit_trials": len(edit),
        "automatic_saves": len(auto), "automatic_save_correct": sum(r["pass"] for r in auto),
        "automatic_save_precision": round(p_prec, 4), "automatic_save_precision_ci95": [round(lo_prec, 4), round(hi_prec, 4)],
        "coverage": round(p_cov, 4), "coverage_ci95": [round(lo_cov, 4), round(hi_cov, 4)],
        "routes": dict(Counter(r.get("route") for r in scored)),
        "escalated": len(escalated), "escalated_with_correct_option": offered_correct,
        "edit_no_change": sum(1 for r in edit if not r["changed"] and r.get("route") != "escalated"),
        "policy_pass": sum(r["pass"] for r in policy), "policy_trials": len(policy),
        "per_family_edit": {f: dict(c) for f, c in sorted(fam.items())},
        "mean_seconds": round(sum(r.get("seconds") or 0 for r in scored) / max(1, len(scored)), 2),
    }
    summary["primary"] = {
        "zero_incorrect_documents_saved": summary["incorrect_documents_saved"] == 0,
        "coverage_at_least_50": summary["coverage"] >= 0.50,
    }
    summary["primary"]["supported"] = summary["valid"] and all(summary["primary"].values())
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
