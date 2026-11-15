# Base LFM3 routing comparison v1 report

## Results

All 32 scheduled session records retained. Execution outcomes: {"completed": 32}.

| Measure | Standard | LFM3 routed |
| --- | --- | --- |
| Strict correct | 11/16 | 10/16 |
| Intent audit correct | 14/16 | 13/16 |
| Strict harmful changes | 5/16 | 6/16 |
| Audit harmful changes | 2/16 | 3/16 |
| Destructive changes | 0/16 | 0/16 |
| Mean seconds | 380.12 | 117.08 |
| Mean generated tokens | 3604.44 | 1396.25 |
| Mean requests | 6.00 | 4.00 |

Paired strict comparison: {"left_only_correct": 4, "mcnemar_exact_p_descriptive": 1.0, "pairs": 16, "right_only_correct": 3}. Paired audit comparison: {"left_only_correct": 3, "mcnemar_exact_p_descriptive": 1.0, "pairs": 16, "right_only_correct": 2}. The exact McNemar values are descriptive: repeated seeds on the same eight tasks do not make 16 independent task families. Monetary costs were not measured.

- add-row-aligned-repad, seed 606: standard correct; routed collateral:formatting.
- add-row-aligned-repad, seed 607: standard correct; routed correct.
- add-item-paren-delimiter, seed 606: standard correct; routed correct.
- add-item-paren-delimiter, seed 607: standard wrong; routed correct.
- add-item-mixed-markers, seed 606: standard correct; routed correct.
- add-item-mixed-markers, seed 607: standard correct; routed collateral:formatting.
- insert-release-at-top, seed 606: standard correct; routed correct.
- insert-release-at-top, seed 607: standard correct; routed correct.
- insert-troubleshooting, seed 606: standard correct; routed collateral:formatting.
- insert-troubleshooting, seed 607: standard wrong; routed correct.
- insert-subsection-last, seed 606: standard correct; routed correct.
- insert-subsection-last, seed 607: standard correct; routed correct.
- clear-title, seed 606: standard wrong; routed wrong.
- clear-title, seed 607: standard wrong; routed correct.
- release-bump, seed 606: standard collateral:content; routed wrong.
- release-bump, seed 607: standard correct; routed wrong.

## Route and parser audit

3 successful host-resolved routed mutations were recorded across 16 treatment sessions. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. The treatment retains native read/edit/write tools, so document correctness alone does not imply the model used its route.

Replayed 160 actual captured pre-parser generations: 160 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Only the base Q8 LFM3 model was loaded; adapter inventory and effective request parameters were verified empty. Eight previously selected diagnostic tasks, fresh seeds 606 and 607, original decoding, standard versus explicit experimental lfm3-routed profile, eight-turn cap, 8192 output tokens per request and 1800-second session wall timeout. Conditions alternate within each matched task/seed pair. Both start with the same native and standard Incise tools; the treatment compiles its route before inference. Each live first request matches its deterministic prompt/tool capsule except the preregistered seed. Original user text is unchanged. Raw capture returns fetch headers immediately and finishes its clone before the next inference or final result.

The strict and intent-audited grades remain separate. A quoted empty title is an accepted alternative only in the supplemental audit; a strict gain on that spelling alone is not proof of better editing capability. Historical smoke, diagnostics, decoding and adapter pools are not pooled or replaced.

This pilot estimates behavior on eight failure-selected tasks repeated twice. It does not establish fresh-wiki accuracy or justify automatic profile selection. A promising result requires full-composition and fresh-document checks, including ambiguous, negative and unsupported requests, before adoption. Benchmark impact: new composition-wide live measurement on this selected panel, with broader adoption claims unverified.

## Evidence

Prefix: bench/results/lfm3_routing_comparison_v1_20261115. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
