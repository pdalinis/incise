# LFM3 profile and turn-budget diagnostic results

## Completion and design

All 32 live sessions and 64 budget checkpoints completed on 2026-11-14 at 02:50 UTC (2026-11-13 at 18:50 PST), with no generation timeouts, worker failures, or configuration mismatches. Each profile has 16 sessions: eight deliberately selected tasks and two seeds. Turn-four and turn-eight states share exactly the same generated prefix. This is a targeted diagnostic following the original smoke failures, not a new overall model-accuracy estimate. The original 960-trial campaign remains unrun.

## Final scores

Under the unchanged strict grader, standard scored 10/16 at four turns and 13/16 at eight turns; safe-small scored 3/16 and 9/16. Under the separately preregistered intent audit, standard scored 12/16 and 15/16; safe-small scored 6/16 and 12/16. The audit accepts only explicitly allowlisted empty-title and release-date spellings, new release-key placement, and exact API-child placements. Original strict outcomes remain unchanged.

For standard, allowing eight turns rescued three sessions and lost none that were correct at four turns. Safe-small rescued six and lost none. On the same 16 task/seed pairs, standard has seven strict wins and no losses against safe-small at four turns, and four wins and no losses at eight. On audited scores those differences are six and three. Repeated seeds on eight selected tasks and dependent checkpoints limit statistical interpretation; reported McNemar values are descriptive.

Strict harmful changed-document counts were standard 6 at four turns and 3 at eight, and safe-small 8 and 6. Audited counts were standard 4 and 1, and safe-small 5 and 3. Two safe-small sessions changed an initially unchanged refusal into a wrong document, so the absence of correct-to-incorrect regressions does not imply every continuation was harmless. Mean session time at eight turns was 343.9 seconds for standard and 387.2 seconds for safe-small; the runtime and machine load limit latency claims.

## What the traces establish

The four-turn cap materially truncates recovery. Later turns repair duplicated list markers, finish multi-section insertions, and correct misplaced section levels. These are observed file changes after turn four, rather than merely more reasoning or calls. Five of the nine successful recoveries include a late native edit or whole-file write; another uses section-body replacement to reconstruct list Markdown. The gain therefore includes general repair time and fallback editing. A fresh native-only eight-turn control remains unmeasured.

The released safe-small bundle did not reduce the difficulty on this selected population. It still generates marker-prefixed list text, invented ordinals, after="end" as if it were a position, and sibling placement where child placement was requested. One changelog session spends all eight turns on refusals and reads without changing the file. Exact list_get access is used but does not reliably prevent the model from putting markers into new item text. Because safe-small changes tool names, schemas, available reads, prompt text, and tool count together, the result does not isolate any one of those components.

Some remaining strict failures are scoring conventions. The audited standard eight-turn score is 15/16, with one remaining whitespace-preservation failure. The remaining audited safe-small failures include literal quote content, duplicated list markers, incorrect hierarchy, and an unchanged operation failure. Additional allowed turns do not repair confidently accepted wrong values when the model ends its turn sequence early.

## Interpretation

The evidence supports a larger recovery budget for further LFM3 evaluation and does not support switching LFM3 to safe-small. It does not establish that Incise beats native editing at eight turns, nor that these rates generalize beyond the selected tasks. No production profile, executor, schema, refusal, task file, or historical claim was changed by this experiment. A future comparison should retain an equal-budget native-only control and distinguish tool execution from repair by raw file rewriting.

## Validation and records

Validated exactly 32 distinct task/seed/profile session keys, 64 graded checkpoints, consistent manifest hashes, no configuration errors, and unchanged frozen collection sources and corpus. There are 384 request/turn JSON trace files. The preflight passed all eight ideal calls per profile, profile/schema equality, native-tool equality, fixture confinement, and a real Pi-loop checkpoint probe. The repository required checks and focused harness tests passed before sampling.

The collector completed every model session, then hit a mixed integer/string histogram-key error while sorting its summary JSON. The already queued reporting-only finalizer produced the valid final analysis and graded records without repeating or changing any model trial. The incomplete collector summary is retained as lfm3_diagnostic_v1_20261113_collector_analysis.partial.txt.

Canonical analysis: bench/results/lfm3_diagnostic_v1_20261113_final_analysis.json. Graded checkpoints: bench/results/lfm3_diagnostic_v1_20261113_final_graded.jsonl. Raw sessions: bench/results/lfm3_diagnostic_v1_20261113_sessions.jsonl. Request and turn snapshots: bench/results/lfm3_diagnostic_v1_20261113_traces. Preregistration: bench/LFM3_DIAGNOSTIC_V1_PLAN.md. The progress JSON is mutable telemetry and has been marked complete.
