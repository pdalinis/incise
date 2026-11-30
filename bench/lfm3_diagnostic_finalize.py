#!/usr/bin/env python3
"""Finalize saved LFM3 checkpoints without changing or repeating model trials.

Collection's in-memory first-mutation histograms can mix numeric turn keys with
the string 'none'. Canonicalize them through JSON before sorted output. This
reporting-only path preserves the original collector and its pinned hashes.
"""
import argparse
import json
from pathlib import Path
import time

import lfm3_diagnostic as diagnostic


def canonical_analysis(rows):
    return json.loads(json.dumps(diagnostic.analysis_for(rows, True)))


def retained_complete_lines(path, manifest_hash):
    rows = {}
    if not path.exists():
        return rows
    for line in path.read_text().splitlines(keepends=True):
        # The collector may currently be appending the final line.
        if not line.endswith("\n"):
            continue
        row = json.loads(line)
        if row["manifest_sha256"] != manifest_hash or row.get("configuration_errors"):
            raise RuntimeError("invalid collector record; no final report produced")
        if row["execution_status"] == "worker_failure":
            raise RuntimeError("collector instrumentation failure; no final report produced")
        rows[(row["task_id"], row["seed"], row["profile"])] = row
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, default=diagnostic.PREFIX)
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()
    artifact = lambda suffix: diagnostic.artifact(args, suffix)
    manifest_path = artifact("_manifest.json")
    manifest_hash = diagnostic.original.composition.sha256_file(manifest_path)
    expected = {(task, seed, profile) for task in diagnostic.TASK_IDS
                for seed in diagnostic.SEEDS for profile in diagnostic.PROFILES}
    while True:
        rows = retained_complete_lines(artifact("_sessions.jsonl"), manifest_hash)
        retry_pending = any(row["retryable_transport"] and row["attempt"] == 0 for row in rows.values())
        if set(rows) == expected and not retry_pending:
            break
        if not args.wait:
            raise SystemExit(f"collection incomplete: {len(rows)}/32 sessions")
        time.sleep(10)
    analysis = canonical_analysis(rows)
    analysis.update(manifest_sha256=manifest_hash,
                    reporting_source_sha256=diagnostic.original.composition.sha256_file(Path(__file__)),
                    reporting_note="Reporting-only JSON key canonicalization; collection and scoring unchanged.")
    diagnostic.original.composition.write_new_json(artifact("_final_analysis.json"), analysis)
    with artifact("_final_graded.jsonl").open("x", encoding="utf-8") as handle:
        for row in rows.values():
            for checkpoint in row["checkpoints"].values():
                grade = {"task_id": row["task_id"], "seed": row["seed"], "profile": row["profile"],
                         **{k: v for k, v in checkpoint.items() if k != "final_document"}}
                handle.write(json.dumps(grade) + "\n")
    print(json.dumps(analysis, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
