#!/usr/bin/env python3
"""Resample bank entries against the local Mellum server and score them.

  reproduce: does a resample repeat the observed action? (strict = same tool
             calls and arguments; loose = same tool names)
For pass turns this is the noise floor (disagreement is not failure, only
variation). For suspect turns it is reproducibility: high = systematic.

Treatments (string substitutions over messages and tool descriptions) can be
applied with --subst FILE, a JSON list of [old, new] pairs, so any host-text
candidate can be scored over the whole bank. Resumable: completed
(id, treatment, seed) triples are skipped. Never executes returned tools.
"""
import argparse
import os
import tempfile
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = Path(os.environ.get("INCISE_REPLAY_BANK", Path(tempfile.gettempdir()) / "incise-replay-bank"))
URL = "http://127.0.0.1:8081/v1/chat/completions"
sys.path.insert(0, str(Path(__file__).parent))
from replay_bank_build import signature  # noqa: E402


def post(req, timeout=600):
    r = urllib.request.Request(URL, json.dumps(req).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


def apply_subst(payload, pairs):
    s = json.dumps(payload)
    hits = 0
    for old, new in pairs:
        o, n = json.dumps(old)[1:-1], json.dumps(new)[1:-1]
        hits += s.count(o)
        s = s.replace(o, n)
    return json.loads(s), hits


def names(sig):
    return sorted({x[0] for x in sig}) if sig != ["TEXT"] else ["TEXT"]


def select(entries, args):
    rnd = random.Random(args.select_seed)
    out = []
    if args.suspects:
        out += [e for e in entries if e["label"] == "suspect"]
    if args.pass_sample:
        by_task = {}
        for e in entries:
            if e["label"] == "pass":
                by_task.setdefault(e["task"], []).append(e)
        tasks = sorted(by_task)
        rnd.shuffle(tasks)
        picked = []
        while len(picked) < args.pass_sample and tasks:
            for t in list(tasks):
                if len(picked) >= args.pass_sample:
                    break
                pool = by_task[t]
                if not pool:
                    tasks.remove(t)
                    continue
                picked.append(pool.pop(rnd.randrange(len(pool))))
        out += picked
    if args.ids:
        want = set(args.ids.split(","))
        out += [e for e in entries if e["id"] in want]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suspects", action="store_true")
    ap.add_argument("--pass-sample", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--treatment", default="control")
    ap.add_argument("--subst", help="JSON file: list of [old, new] pairs")
    ap.add_argument("--select-seed", type=int, default=7)
    ap.add_argument("--out", default=str(BANK / "samples.jsonl"))
    a = ap.parse_args()

    entries = [json.loads(l) for l in open(BANK / "turns.jsonl")]
    chosen = select(entries, a)
    pairs = json.loads(Path(a.subst).read_text()) if a.subst else []
    done = set()
    if Path(a.out).exists():
        for l in open(a.out):
            r = json.loads(l)
            done.add((r["id"], r["treatment"], r["seed"]))
    print(f"{len(chosen)} entries x k={a.k}, treatment={a.treatment}", file=sys.stderr)
    t0 = time.time()
    with open(a.out, "a") as fh:
        for n, e in enumerate(chosen):
            payload = json.loads((BANK / "payloads" / f"{e['id']}.json").read_text())
            payload, hits = apply_subst(payload, pairs)
            if pairs and hits == 0 and a.treatment != "control":
                # treatment cannot affect this request; record that, do not spend GPU
                fh.write(json.dumps({"id": e["id"], "treatment": a.treatment, "seed": None,
                                     "label": e["label"], "unaffected": True}) + "\n")
                continue
            payload["stream"] = False
            payload.pop("stream_options", None)
            for j in range(a.k):
                seed = 5000 + j
                if (e["id"], a.treatment, seed) in done:
                    continue
                payload["seed"] = seed
                started = time.time()
                try:
                    resp = post(payload)
                    ch = resp["choices"][0]
                    msg = ch["message"]
                    turn = {"tool_calls": msg.get("tool_calls") or [], "content": msg.get("content")}
                    sig = signature(turn)
                    rec = {"finish": ch.get("finish_reason"), "usage": resp.get("usage"),
                           "content": (msg.get("content") or "")[:800], "signature": sig,
                           "strict": sig == e["signature"], "loose": names(sig) == names(e["signature"])}
                except Exception as exc:  # record and continue; never retry silently
                    rec = {"error": repr(exc)[:300]}
                rec.update({"id": e["id"], "task": e["task"], "label": e["label"],
                            "suspect_reason": e.get("suspect_reason"), "treatment": a.treatment,
                            "seed": seed, "subst_hits": hits, "seconds": round(time.time() - started, 2)})
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
            el = time.time() - t0
            print(f"  [{n+1}/{len(chosen)}] {e['label']:8s} {e['task']} ({el/60:.1f} min)", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
