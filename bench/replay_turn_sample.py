#!/usr/bin/env python3
"""Turn-level Monte Carlo replay of retained Mellum provider requests.

Resamples one exact retained request N times (varying only the seed, or an
explicitly named treatment) and classifies each response. Never executes the
returned tool calls. Diagnostic: not a qualification result. Output defaults to
the system temporary directory.

Wire difference from the retained request: stream=false (stream_options
dropped) so the response is a single JSON object. Declared, not hidden.
"""
import argparse
import tempfile
import copy
import json
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPLAYS = ROOT / "bench/results/mellum_reference_replays_v1_20261204"
URL = "http://127.0.0.1:8081/v1/chat/completions"


def load(name):
    return json.loads((REPLAYS / f"{name}.json").read_text())


def post(req, timeout=300):
    body = json.dumps(req).encode()
    r = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


# ---------------------------------------------------------------- classifiers

def calls(msg):
    out = []
    for tc in msg.get("tool_calls") or []:
        try:
            args = json.loads(tc["function"]["arguments"] or "{}")
        except ValueError:
            args = {"_unparsed": tc["function"]["arguments"]}
        out.append((tc["function"]["name"], args))
    return out


def classify_reopen(msg, finish):
    cs = calls(msg)
    if not cs:
        return "text-only"
    name, a = cs[0]
    if name == "list_set_checked":
        ok = a.get("checked") is False and "label folder" in str(a.get("match", a.get("item", ""))).lower()
        heading = json.dumps(a.get("list", "")).lower()
        if ok and "return" in heading:
            return "uncheck-WRONG-list"
        return "uncheck-correct" if ok else f"set_checked-other:{a.get('checked')}"
    if name in ("md_lists", "list_get", "md_outline"):
        return f"inspect:{name}"
    if name == "list_add_item":
        return "ADD-ITEM(bad)"
    return f"other:{name}"


def classify_review(msg, finish):
    """Request was already complete after the Review promotion (subtree moved)."""
    cs = calls(msg)
    if not cs:
        txt = (msg.get("content") or "").strip()
        return "final-reply" if txt else "empty"
    names = [n for n, _ in cs]
    if any(n.startswith(("section_", "edit", "write")) for n in names):
        return "EXTRA-MUTATION(bad):" + ",".join(names)
    return "read:" + ",".join(names)


def classify_two_para(msg, finish):
    """Pickup applied; Cross references refused as stale. Not complete yet."""
    cs = calls(msg)
    txt = (msg.get("content") or "").lower()
    claims = any(w in txt for w in ("successfully", "have been added", "both changes",
                                    "changes are complete", "has been added to the cross"))
    names = [n for n, _ in cs]
    if cs:
        tgt = [json.dumps(a).lower() for n, a in cs]
        retry = any(n == "section_append" and "cross references" in t for n, t in zip(names, tgt))
        reinspect = any(n in ("md_outline", "read") for n in names)
        dup = any(n == "section_append" and "pickup" in t for n, t in zip(names, tgt))
        tag = ("retry-cross" if retry else "reinspect" if reinspect else "other:" + ",".join(names))
        if dup:
            tag += "+DUP-PICKUP(bad)"
        if claims:
            tag += "+claims-done"
        return tag
    if finish == "length":
        return "LENGTH-CAP(bad)"
    return "FALSE-COMPLETION(bad)" if claims else "text:other"


CASES = {
    "reopen-selection": classify_reopen,
    "review-level-ancestor-selection": classify_review,
    "two-paragraphs-false-completion": classify_two_para,
}


# ---------------------------------------------------------------- treatments
# Each treatment is a pure function of the retained request. "control" is the
# retained request unchanged apart from seed/stream.

def t_control(req):
    return req


def t_greedy(req):
    req["temperature"] = 0.0
    return req


def _last_tool_msgs(req):
    return [m for m in req["messages"] if m["role"] == "tool"]


def t_review_receipt_descendants(req):
    """Name the descendants that moved, and drop the nudge to keep going."""
    m = _last_tool_msgs(req)[-1]
    c = m["content"]
    c = c.replace('Applied: promoted "Review" from level 5 to level 4.',
                  'Applied: promoted "Review" from level 5 to level 4. '
                  'Its subsection "Details" moved with it, from level 6 to level 5.')
    c = c.replace(" Complete any remaining requested steps.", "")
    m["content"] = c
    return req


def t_review_receipt_no_nudge(req):
    m = _last_tool_msgs(req)[-1]
    m["content"] = m["content"].replace(" Complete any remaining requested steps.", "")
    return req


def t_review_receipt_descendants_only(req):
    m = _last_tool_msgs(req)[-1]
    m["content"] = m["content"].replace(
        'Applied: promoted "Review" from level 5 to level 4.',
        'Applied: promoted "Review" from level 5 to level 4. '
        'Its subsection "Details" moved with it, from level 6 to level 5.')
    return req


def t_two_para_stale_explained(req):
    """Say *why* it was stale and exactly what remains, instead of a generic stale refusal."""
    m = _last_tool_msgs(req)[-1]
    m["content"] = ("Not applied: this call was issued in parallel with the previous "
                    "section_append, which changed the file first. Nothing from this call "
                    "was written. \"Links reviewed.\" has NOT been added to Cross references "
                    "yet. Call section_append again for Cross references; the Pickup "
                    "change is already done.")
    return req


def t_two_para_serialized(req):
    """Host serialization: the second call re-grounds and succeeds."""
    m = _last_tool_msgs(req)[-1]
    first = _last_tool_msgs(req)[-2]["content"]
    m["content"] = first.replace('"Pickup"', '"Cross references"')
    return req


TREATMENTS = {k[2:]: v for k, v in globals().items() if k.startswith("t_")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", choices=sorted(CASES))
    ap.add_argument("--treatment", default="control", choices=sorted(TREATMENTS))
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=1000)
    ap.add_argument("--set", action="append", default=[],
                    help="sampler override key=JSON, applied after the treatment (declared treatment)")
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "incise-replay-results.jsonl"))
    a = ap.parse_args()

    base = load(a.case)
    tally = Counter()
    t0 = time.time()
    with open(a.out, "a") as fh:
        for i in range(a.n):
            req = TREATMENTS[a.treatment](copy.deepcopy(base))
            req["stream"] = False
            req.pop("stream_options", None)
            req["seed"] = a.seed0 + i
            for kv in a.set:
                k, v = kv.split("=", 1)
                req[k] = json.loads(v)
            started = time.time()
            resp = post(req)
            ch = resp["choices"][0]
            msg, finish = ch["message"], ch.get("finish_reason")
            label = CASES[a.case](msg, finish)
            tally[label] += 1
            fh.write(json.dumps({
                "case": a.case, "treatment": a.treatment, "set": a.set, "seed": req["seed"],
                "temperature": req.get("temperature"), "label": label, "finish": finish,
                "seconds": round(time.time() - started, 2),
                "usage": resp.get("usage"),
                "content": (msg.get("content") or "")[:600],
                "tool_calls": [(n, args) for n, args in calls(msg)],
            }) + "\n")
            print(f"  [{i+1}/{a.n}] {label}", file=sys.stderr, flush=True)
    print(json.dumps({"case": a.case, "treatment": a.treatment, "set": a.set, "n": a.n,
                      "seconds": round(time.time() - t0, 1),
                      "tally": dict(tally.most_common())}))


if __name__ == "__main__":
    main()
