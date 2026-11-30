# Base LFM3 native write preference v1 report

## Results

All 32 scheduled session records retained. Execution outcomes: {"completed": 32}.

| Measure | Routed with native writes | Routed without native writes |
| --- | --- | --- |
| Strict correct | 9/16 | 14/16 |
| Intent audit correct | 13/16 | 14/16 |
| Strict harmful changes | 7/16 | 0/16 |
| Audit harmful changes | 3/16 | 0/16 |
| Destructive changes | 0/16 | 0/16 |
| Mean seconds | 106.69 | 152.07 |
| Mean generated tokens | 1242.19 | 1871.25 |
| Mean requests | 4.25 | 4.75 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.0625, "pairs": 16, "right_only_correct": 5}. Paired audit comparison: {"left_only_correct": 2, "mcnemar_exact_p_descriptive": 1.0, "pairs": 16, "right_only_correct": 3}. The exact McNemar values are descriptive: repeated seeds on the same eight tasks do not make 16 independent task families. Monetary costs were not measured.

- add-row-aligned-repad, seed 708: native writes exposed correct; native writes hidden correct.
- add-row-aligned-repad, seed 709: native writes exposed correct; native writes hidden correct.
- add-item-paren-delimiter, seed 708: native writes exposed correct; native writes hidden correct.
- add-item-paren-delimiter, seed 709: native writes exposed correct; native writes hidden correct.
- add-item-mixed-markers, seed 708: native writes exposed collateral:formatting; native writes hidden correct.
- add-item-mixed-markers, seed 709: native writes exposed collateral:formatting; native writes hidden correct.
- insert-release-at-top, seed 708: native writes exposed correct; native writes hidden correct.
- insert-release-at-top, seed 709: native writes exposed correct; native writes hidden correct.
- insert-troubleshooting, seed 708: native writes exposed collateral:formatting; native writes hidden correct.
- insert-troubleshooting, seed 709: native writes exposed correct; native writes hidden correct.
- insert-subsection-last, seed 708: native writes exposed correct; native writes hidden correct.
- insert-subsection-last, seed 709: native writes exposed correct; native writes hidden correct.
- clear-title, seed 708: native writes exposed wrong; native writes hidden correct.
- clear-title, seed 709: native writes exposed wrong; native writes hidden correct.
- release-bump, seed 708: native writes exposed wrong; native writes hidden wrong.
- release-bump, seed 709: native writes exposed wrong; native writes hidden wrong.

## Route and parser audit

Tool-choice measurements: {"routed-native": {"native_write_attempts": 12, "post_route_native_write_attempts": 0, "read_attempts": 35, "sessions": 16, "sessions_attempting_route": 5, "successful_native_writes": 12, "successful_routed_mutations": 5}, "routed-no-native-writes": {"native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 48, "sessions": 16, "sessions_attempting_route": 14, "successful_native_writes": 0, "successful_routed_mutations": 14}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. Both conditions retain read. The treatment hides native edit/write only for a validated route and leaves them hidden after success; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 144 actual captured pre-parser generations: 144 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Only the base Q8 LFM3 model was loaded; adapter inventory and effective request parameters were verified empty. Eight previously selected diagnostic tasks, fresh seeds 708 and 709, original decoding, the same experimental lfm3-routed profile in both conditions, eight-turn cap, 8192 output tokens per request and 1800-second session wall timeout. Conditions alternate within each matched task/seed pair. Both compile the same host-owned route. The only paired first-request difference is whether native edit/write are declared; the system instructions, original user text, route definition and resolved arguments are identical. Each live first request matches its deterministic prompt/tool capsule except the preregistered seed. Original user text is unchanged. Raw capture returns fetch headers immediately and finishes its clone before the next inference or final result.

The strict and intent-audited grades remain separate. A quoted empty title is an accepted alternative only in the supplemental audit; a strict gain on that spelling alone is not proof of better editing capability. Historical smoke, diagnostics, decoding and adapter pools are not pooled or replaced.

This pilot estimates behavior on eight failure-selected tasks repeated twice. It does not establish fresh-wiki accuracy or justify automatic profile selection. A promising result requires full-composition and fresh-document checks, including ambiguous, negative and unsupported requests, before adoption. Benchmark impact: new composition-wide live measurement on this selected panel, with broader adoption claims unverified.

## Evidence

Prefix: bench/results/lfm3_native_preference_v1_20261116. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
