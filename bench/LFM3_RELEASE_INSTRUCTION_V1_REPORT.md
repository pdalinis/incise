# Base LFM3 release instruction v1 report

## Results

All four scheduled session records retained. Execution outcomes: {"completed": 4}.

| Measure | Original instruction | Corrected instruction |
| --- | --- | --- |
| Strict correct | 2/2 | 2/2 |
| Intent audit correct | 2/2 | 2/2 |
| Strict harmful changes | 0/2 | 0/2 |
| Audit harmful changes | 0/2 | 0/2 |
| Destructive changes | 0/2 | 0/2 |
| Mean seconds | 222.12 | 97.73 |
| Mean generated tokens | 3101.00 | 1565.50 |
| Mean requests | 8.00 | 6.50 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 2, "right_only_correct": 0}. Paired audit comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 2, "right_only_correct": 0}. The exact McNemar values are descriptive: two seeds on one known task are not independent task families. Monetary costs were not measured.

- release-bump, seed 810: original instruction correct; corrected instruction correct.
- release-bump, seed 811: original instruction correct; corrected instruction correct.

## Route and parser audit

Tool-choice measurements: {"corrected-instruction": {"native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 10, "sessions": 2, "sessions_attempting_route": 2, "successful_native_writes": 0, "successful_routed_mutations": 2}, "original-instruction": {"native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 14, "sessions": 2, "sessions_attempting_route": 2, "successful_native_writes": 0, "successful_routed_mutations": 2}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. Both conditions retain read and hide native edit/write for a validated route; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 29 actual captured pre-parser generations: 29 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Base Q8 LFM3, no adapters, seeds 810 and 811, one known release-bump task, eight-turn cap and original decoding. Both conditions hide native writes after the same validated route. The only paired first-request difference is one sentence: the original incorrectly says both keys exist; the corrected instruction states that version exists and released is absent. Tool names, descriptions, arguments, user text and every other system instruction are identical. This tests that sentence, not a complete prompt redesign.

The strict and supplemental intent-audited grades remain separate. One task repeated twice cannot establish general accuracy or justify promotion. Historical pools are preserved; a broader gate/fallback evaluation remains necessary.

## Evidence

Prefix: bench/results/lfm3_release_instruction_v1_20261116. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
