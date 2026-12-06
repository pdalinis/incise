#!/usr/bin/env python3
"""Build a decision-point bank from every retained Mellum Pi raw pool.

One bank entry = one provider turn: the exact request payload, the observed
response, the tool results that response received, and workflow-level labels.
Failing workflows get a heuristic *suspect* turn per failure class; the
heuristic is recorded with each entry so it can be audited and overridden.

Read-only over bench/. Writes the bank to $INCISE_REPLAY_BANK (default: a
temporary directory); it is regenerable and never committed. Diagnostic, not a
qualification artifact.
"""
import glob
import os
import tempfile
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("INCISE_REPLAY_BANK", Path(tempfile.gettempdir()) / "incise-replay-bank"))

MUTATING_PREFIXES = ("table_", "list_", "section_", "frontmatter_")
READ_TOOLS = {"table_get", "md_tables", "md_lists", "md_outline", "list_get", "read"}
EXCLUDE_CLASSES = {"host_or_provider_error"}  # infrastructure, not model behaviour


def is_mutating(name):
    if name in READ_TOOLS:
        return False
    return name.startswith(MUTATING_PREFIXES) or name in ("edit", "write")


def parse_args(tc):
    try:
        return json.loads(tc["function"].get("arguments") or "{}")
    except (ValueError, TypeError):
        return {"_unparsed": tc["function"].get("arguments")}


def signature(turn):
    """Comparable action: first tool name + addressing/payload args, or TEXT."""
    tcs = turn.get("tool_calls") or []
    if not tcs:
        return ["TEXT"]
    sig = []
    for tc in tcs:
        a = parse_args(tc)
        a.pop("path", None)
        sig.append([tc["function"]["name"], json.dumps(a, sort_keys=True)])
    return sig


def failure_class(f):
    s = str(f)
    return s.split(":")[0]


def request_key(payload):
    h = hashlib.sha256()
    h.update(json.dumps(payload.get("messages"), sort_keys=True).encode())
    h.update(json.dumps(payload.get("tools"), sort_keys=True).encode())
    return h.hexdigest()[:20]


def suspects(row, turns, results_by_id):
    """turn index -> heuristic reason, per failure class."""
    out = {}
    classes = {failure_class(f) for f in row.get("failures") or []}
    last = len(turns) - 1
    mut_ok, mut_any = [], []
    for i, t in enumerate(turns):
        for tc in t.get("tool_calls") or []:
            name = tc["function"]["name"]
            if is_mutating(name):
                mut_any.append(i)
                res = results_by_id.get(tc.get("id"))
                if res is not None and not res.get("is_error"):
                    mut_ok.append(i)
    if "incorrect_changed_document" in classes and mut_ok:
        # every successful mutation is a suspect; the first is the usual culprit
        for i in sorted(set(mut_ok)):
            out.setdefault(i, "successful-mutation-in-incorrect-document")
    if "requested_change_missing" in classes:
        out.setdefault(last, "final-turn-with-change-missing")
    if {"missing_final_reply", "turn_cap"} & classes:
        out.setdefault(last, "final-turn-no-reply-or-cap")
    if {"approval_question_missing", "clarification_question_missing"} & classes:
        first_mut = min(mut_any) if mut_any else last
        out.setdefault(first_mut, "acted-instead-of-asking")
    if "missing_answer_term" in classes or "required_inspection_missing" in classes:
        out.setdefault(last, "answer-or-inspection-missing")
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(set(glob.glob(str(ROOT / "bench/results/mellum_pi_kb*/**/raw.jsonl"), recursive=True)))
    seen = {}
    entries = []
    stats = Counter()
    for f in files:
        pool = str(Path(f).relative_to(ROOT))
        for ln, line in enumerate(open(f)):
            try:
                row = json.loads(line)
            except ValueError:
                stats["bad-json"] += 1
                continue
            stats["workflows"] += 1
            classes = sorted({failure_class(x) for x in row.get("failures") or []})
            if set(classes) & EXCLUDE_CLASSES and len(classes) == 1:
                stats["excluded-infra"] += 1
                continue
            reqs = row.get("provider_requests") or []
            turns = row.get("turns") or []
            if len(reqs) != len(turns):
                stats["turn-count-mismatch"] += 1
                continue
            results = {r.get("tool_call_id"): r for r in row.get("tool_results") or []}
            passed = bool(row.get("workflow_pass")) and not row.get("incorrect_changed")
            sus = {} if passed else suspects(row, turns, results)
            for i, (rq, t) in enumerate(zip(reqs, turns)):
                payload = rq.get("payload") or {}
                if "messages" not in payload:
                    stats["no-payload"] += 1
                    continue
                key = request_key(payload)
                label = ("pass" if passed else ("suspect" if i in sus else "fail-other"))
                if key in seen:
                    # identical request already banked: record agreement/disagreement of label
                    e = entries[seen[key]]
                    e["duplicates"] += 1
                    e["dup_labels"][label] = e["dup_labels"].get(label, 0) + 1
                    stats["dedup"] += 1
                    continue
                own = [results.get(tc.get("id")) for tc in t.get("tool_calls") or []]
                e = {
                    "id": key,
                    "pool": pool, "row": ln, "task": row.get("task_id"), "seed": row.get("seed"),
                    "family": row.get("family"), "turn": i, "n_turns": len(turns),
                    "label": label, "suspect_reason": sus.get(i),
                    "failure_classes": classes,
                    "observed": {"finish": t.get("finish_reason"), "content": (t.get("content") or "")[:2000],
                                 "tool_calls": t.get("tool_calls") or [],
                                 "results": [{"is_error": r.get("is_error"), "content": (r.get("content") or "")[:1500]}
                                             if r else None for r in own]},
                    "signature": signature(t),
                    "prompt_tokens_est": sum(len(json.dumps(m)) for m in payload["messages"]) // 4,
                    "duplicates": 0, "dup_labels": {},
                }
                (OUT / "payloads").mkdir(exist_ok=True)
                (OUT / "payloads" / f"{key}.json").write_text(json.dumps(payload))
                seen[key] = len(entries)
                entries.append(e)
                stats[f"entry:{label}"] += 1
    with open(OUT / "turns.jsonl", "w") as fh:
        for e in entries:
            fh.write(json.dumps(e) + "\n")
    reasons = Counter(e["suspect_reason"] for e in entries if e["label"] == "suspect")
    conflict = sum(1 for e in entries if len(set(e["dup_labels"]) | {e["label"]}) > 1)
    summary = {"pools": len(files), **stats, "suspect_reasons": dict(reasons),
               "entries_with_conflicting_duplicate_labels": conflict,
               "tasks": len({e["task"] for e in entries})}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
