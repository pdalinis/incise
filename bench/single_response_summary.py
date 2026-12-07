#!/usr/bin/env python3
"""Summarize plan_vs_tools results: pass rate and incorrect documents per arm and family.

Paired comparison on cases every arm completed; Wilson 95% intervals; exact
McNemar (binomial) on discordant pairs between each tool arm and plan.
"""
import json
import math
import sys
from collections import defaultdict


def wilson(k, n, z=1.96):
    if not n:
        return 0, 0, 0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0, c - h), min(1, c + h)


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main(path, ref="plan"):
    rows = [json.loads(l) for l in open(path)]
    key = lambda r: (r["id"], r["source"], r["seed"], r.get("thinking"))
    by = defaultdict(dict)
    for r in rows:
        by[key(r)][r["arm"]] = r
    arms = sorted({r["arm"] for r in rows})
    full = {k: v for k, v in by.items() if all(a in v for a in arms)}
    print(f"{path}: {len(full)} paired cases, arms {arms}")
    errs = sum(1 for r in rows if r.get("error"))
    if errs:
        print(f"  transport errors: {errs}")
    for a in arms:
        rs = [v[a] for v in full.values()]
        k = sum(r["pass"] for r in rs)
        w = sum(bool(r.get("incorrect_changed")) for r in rs)
        p, lo, hi = wilson(k, len(rs))
        secs = [r.get("seconds", 0) or 0 for r in rs]
        toks = [((r.get("usage") or {}).get("completion_tokens") or 0) for r in rs]
        print(f"  {a:8s} pass {k}/{len(rs)} = {p:.0%} [{lo:.0%}-{hi:.0%}]   incorrect docs {w}   "
              f"mean {sum(secs)/len(secs):.1f}s, {sum(toks)/len(toks):.0f} out tok")
    if ref in arms:
        for a in arms:
            if a == ref:
                continue
            b = sum(1 for v in full.values() if v[a]["pass"] and not v[ref]["pass"])
            c = sum(1 for v in full.values() if v[ref]["pass"] and not v[a]["pass"])
            print(f"  {ref} vs {a}: {ref}-only wins {c}, {a}-only wins {b}, McNemar p={mcnemar(b, c):.4f}")
    fams = sorted({v[arms[0]]["family"] for v in full.values()})
    print("\n  family        " + "".join(f"{a:>14s}" for a in arms))
    for f in fams:
        vs = [v for v in full.values() if v[arms[0]]["family"] == f]
        cells = []
        for a in arms:
            k = sum(v[a]["pass"] for v in vs)
            w = sum(bool(v[a].get("incorrect_changed")) for v in vs)
            cells.append(f"{k}/{len(vs)}" + (f" ({w}w)" if w else ""))
        print(f"  {f:13s} " + "".join(f"{c:>14s}" for c in cells))


if __name__ == "__main__":
    ref = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--ref=")), "plan")
    for p in [x for x in sys.argv[1:] if not x.startswith("--ref=")]:
        main(p, ref)
        print()
