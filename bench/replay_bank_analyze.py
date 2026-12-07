#!/usr/bin/env python3
"""Summarize bank samples: noise floor on pass turns, reproducibility on suspects.

Wilson 95% intervals throughout. Reproducibility per suspect entry is the
fraction of k resamples that repeat the observed action; an entry is called
systematic when loose reproduction >= 3/4.
"""
import json
import os
import tempfile
import math
import sys
from collections import defaultdict, Counter
from pathlib import Path

BANK = Path(os.environ.get("INCISE_REPLAY_BANK", Path(tempfile.gettempdir()) / "incise-replay-bank"))


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0, c - h), min(1, c + h))


def fmt(k, n):
    p, lo, hi = wilson(k, n)
    return f"{k}/{n} = {p:.0%} [{lo:.0%}-{hi:.0%}]"


def main(path=BANK / "samples.jsonl", treatment="control"):
    rows = [json.loads(l) for l in open(path)]
    rows = [r for r in rows if r.get("treatment") == treatment and not r.get("unaffected")]
    errs = [r for r in rows if "error" in r]
    rows = [r for r in rows if "error" not in r]
    entries = {json.loads(l)["id"]: json.loads(l) for l in open(BANK / "turns.jsonl")}
    by = defaultdict(list)
    for r in rows:
        by[r["id"]].append(r)
    print(f"treatment={treatment} samples={len(rows)} errors={len(errs)} entries={len(by)}")
    for label in ("pass", "suspect"):
        rs = [r for r in rows if r["label"] == label]
        if not rs:
            continue
        print(f"\n{label}: strict {fmt(sum(r['strict'] for r in rs), len(rs))}; "
              f"loose {fmt(sum(r['loose'] for r in rs), len(rs))}; "
              f"length-cap {sum(r['finish'] == 'length' for r in rs)}")
    sus = {i: v for i, v in by.items() if v[0]["label"] == "suspect"}
    if sus:
        sysm = {i for i, v in sus.items() if sum(r["loose"] for r in v) / len(v) >= 0.75}
        print(f"\nsuspect entries systematic (loose >= 75%): {len(sysm)}/{len(sus)}")
        reasons = defaultdict(lambda: [0, 0])
        for i, v in sus.items():
            reasons[v[0]["suspect_reason"]][0] += i in sysm
            reasons[v[0]["suspect_reason"]][1] += 1
        for k, (a, b) in sorted(reasons.items(), key=lambda x: -x[1][1]):
            print(f"  {k:45s} systematic {a}/{b}")
        print("\nsystematic suspects by task:")
        c = Counter(entries[i]["task"] for i in sysm)
        print("  " + ", ".join(f"{t}:{n}" for t, n in c.most_common()))
        out = BANK / "systematic_suspects.json"
        out.write_text(json.dumps(sorted(sysm), indent=1))
        print(f"\nwrote {out.relative_to(BANK.parent.parent)}")


if __name__ == "__main__":
    main(*(sys.argv[1:2] or []), *(sys.argv[2:3] or []))
