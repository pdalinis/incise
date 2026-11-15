# LFM3 adapter control v2 report

## Results

Completed saved-run analysis. Execution outcomes: {"completed": 16}.

| Measure | Base | Hermes adapter |
| --- | --- | --- |
| Strict correct | 5/8 | 6/8 |
| Supplemental audit correct | 6/8 | 7/8 |
| Strict harmful changes | 3/8 | 2/8 |
| Audit harmful changes | 2/8 | 1/8 |
| Mean seconds | 431.62 | 580.00 |
| Mean generated tokens | 4441.88 | 3699.75 |
| Mean model requests | 6.50 | 6.00 |

Strict paired outcomes: base-only correct 0, adapter-only correct 1; descriptive exact McNemar p = 1.0. Monetary costs were not measured.

- add-row-aligned-repad: base correct; Hermes correct.
- add-item-paren-delimiter: base correct; Hermes correct.
- add-item-mixed-markers: base wrong; Hermes collateral:formatting.
- insert-release-at-top: base correct; Hermes correct.
- insert-troubleshooting: base wrong; Hermes correct.
- insert-subsection-last: base correct; Hermes correct.
- clear-title: base wrong; Hermes wrong.
- release-bump: base correct; Hermes correct.

## Parser observation

Replayed 100 actual raw generations on the pinned CPU parser; 100 matched the delivered calls, with 0 replay errors. 0 raw generations contained a tool-call marker but no parsed call. Marker presence alone does not establish that a valid call was dropped. Inspect raw replay records and source traces before attributing any task failure to parsing. This prospective observation does not reconstruct unavailable raw output from older runs.

## Conditions and limits

Version 1 stopped after six sessions because its capture wrapper delayed fetch completion and triggered a client timeout. That interrupted pool is preserved and is not pooled with this fresh version 2 run. Version 2 returns headers immediately, captures the cloned response concurrently and waits at the next-request/final barrier.

Benchmark impact: targeted live remeasurement required; this is the new named measurement. Eight failure-selected tasks, fresh seed 505, standard Pi/Incise tools, original decoding and eight-turn cap. The only paired provider-input difference is LoRA scale 0 versus 1. Both use identical resident adapter, Q8 base and pinned runtime. The manifest pins source hashes, model/runtime/binary/adapter hashes, tool definitions, prompts and server settings. Raw capture observes a cloned response concurrently in both conditions and verifies effective adapter scale and seed.

The supplemental intent audit remains separate from strict grading. A single seed on eight selected tasks does not establish overall accuracy, reproduce the authors' Hermes/data-analysis results or support automatic adapter promotion. Confirm promising transfer on fresh documents and multiple seeds. A failure to transfer does not disprove Incise-specific training. Historical smoke, diagnostic and sampling claims retain their original scopes.

## Evidence

Run prefix: bench/results/lfm3_adapter_control_v2_20261115. Retained manifest, raw sessions, graded checkpoints, final analysis, raw parser replay, and base/hermes trace directories. Progress JSON is explicitly mutable telemetry. All final analysis uses saved records; no reporting-stage model inference.
