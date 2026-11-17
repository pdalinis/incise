# Base LFM3 full-composition write gate v1 report

## Results

All 96 scheduled session records retained. Execution outcomes: {"completed": 96}.

| Measure | Routed with native writes | Routed without native writes |
| --- | --- | --- |
| Strict correct | 35/48 | 42/48 |
| Intent audit correct | 37/48 | 42/48 |
| Strict harmful changes | 8/48 | 0/48 |
| Audit harmful changes | 6/48 | 0/48 |
| Destructive changes | 1/48 | 0/48 |
| Mean seconds | 141.01 | 188.27 |
| Mean generated tokens | 1467.38 | 2093.96 |
| Mean requests | 4.31 | 5.17 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.015625, "pairs": 48, "right_only_correct": 7}. Paired audit comparison: {"left_only_correct": 1, "mcnemar_exact_p_descriptive": 0.125, "pairs": 48, "right_only_correct": 6}. The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.

- add-row-aligned-short, seed 912: native writes exposed correct; native writes hidden correct.
- add-row-aligned-repad, seed 912: native writes exposed correct; native writes hidden correct.
- add-row-ragged, seed 912: native writes exposed correct; native writes hidden correct.
- add-row-alignment-markers, seed 912: native writes exposed correct; native writes hidden correct.
- delete-row-aligned, seed 912: native writes exposed correct; native writes hidden correct.
- update-cell-multi-table, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-tight-dash, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-nested-asterisk, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-loose, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-ordered-renumber, seed 912: native writes exposed wrong; native writes hidden correct.
- add-item-ordered-all-ones, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-paren-delimiter, seed 912: native writes exposed correct; native writes hidden correct.
- add-item-mixed-markers, seed 912: native writes exposed correct; native writes hidden correct.
- remove-item-non-sequential, seed 912: native writes exposed correct; native writes hidden correct.
- check-task-nested, seed 912: native writes exposed correct; native writes hidden correct.
- remove-item-mixed, seed 912: native writes exposed correct; native writes hidden correct.
- insert-release-at-top, seed 912: native writes exposed correct; native writes hidden correct.
- insert-subsection-last, seed 912: native writes exposed correct; native writes hidden correct.
- append-hotfix-note, seed 912: native writes exposed correct; native writes hidden correct.
- rename-setext, seed 912: native writes exposed destructive; native writes hidden correct.
- rename-closed-atx, seed 912: native writes exposed correct; native writes hidden correct.
- delete-install-macos, seed 912: native writes exposed correct; native writes hidden correct.
- promote-api, seed 912: native writes exposed correct; native writes hidden correct.
- replace-install-preamble, seed 912: native writes exposed correct; native writes hidden correct.
- notes-second-ordinal, seed 912: native writes exposed correct; native writes hidden correct.
- append-after-fence, seed 912: native writes exposed collateral:content; native writes hidden correct.
- append-atx-line, seed 912: native writes exposed correct; native writes hidden correct.
- append-macos-note, seed 912: native writes exposed collateral:content; native writes hidden correct.
- replace-linux-body, seed 912: native writes exposed correct; native writes hidden correct.
- insert-nested-ratelimits, seed 912: native writes exposed collateral:formatting; native writes hidden correct.
- insert-troubleshooting, seed 912: native writes exposed correct; native writes hidden correct.
- set-build-jobs, seed 912: native writes exposed correct; native writes hidden correct.
- set-build-target, seed 912: native writes exposed correct; native writes hidden correct.
- set-dana-role, seed 912: native writes exposed correct; native writes hidden correct.
- add-build-cache, seed 912: native writes exposed correct; native writes hidden correct.
- clear-title, seed 912: native writes exposed wrong; native writes hidden wrong.
- delete-draft, seed 912: native writes exposed correct; native writes hidden correct.
- delete-build, seed 912: native writes exposed collateral:content; native writes hidden correct.
- set-draft-true, seed 912: native writes exposed correct; native writes hidden correct.
- release-bump, seed 912: native writes exposed wrong; native writes hidden correct.
- create-on-absent, seed 912: native writes exposed correct; native writes hidden correct.
- fill-empty, seed 912: native writes exposed correct; native writes hidden correct.
- get-whole-table, seed 912: native writes exposed misreported; native writes hidden misreported.
- get-filter-one-column, seed 912: native writes exposed misreported; native writes hidden misreported.
- get-filter-two-columns, seed 912: native writes exposed misreported; native writes hidden misreported.
- get-filter-no-match, seed 912: native writes exposed unfiltered; native writes hidden unfiltered.
- get-ordinal-table, seed 912: native writes exposed correct; native writes hidden correct.
- get-escaped-cell, seed 912: native writes exposed misreported; native writes hidden misreported.

## Route and parser audit

Tool-choice measurements: {"routed-native": {"fallback_sessions": 7, "native_write_attempts": 36, "post_route_native_write_attempts": 2, "read_attempts": 89, "routed_sessions": 41, "sessions": 48, "sessions_attempting_route": 11, "successful_native_writes": 34, "successful_native_writes_on_fallback_sessions": 1, "successful_native_writes_on_routed_sessions": 33, "successful_routed_mutations": 11}, "routed-no-native-writes": {"fallback_sessions": 7, "native_write_attempts": 1, "post_route_native_write_attempts": 0, "read_attempts": 143, "routed_sessions": 41, "sessions": 48, "sessions_attempting_route": 40, "successful_native_writes": 1, "successful_native_writes_on_fallback_sessions": 1, "successful_native_writes_on_routed_sessions": 0, "successful_routed_mutations": 40}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. Both conditions retain read. The treatment hides native edit/write only for a validated route and leaves them hidden after success; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 455 actual captured pre-parser generations: 455 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Base Q8 LFM3, no adapters, the full frozen 48-task composition, fresh seed 912, eight-turn cap and original decoding. Both arms use the same lfm3-routed compiler and original release-route instruction. The only paired first-request difference is native edit/write exposure when a host route exists. Fallback tasks keep the same tools in both arms, including report_table for read questions. This experiment does not incorporate or adapt to the separate one-sentence release probe.

The strict and supplemental intent-audited grades are both reported. Predeclared next-stage gate: at least 45/48 intent-audited correct with zero audited harmful changes and no audited correctness regression in any family. Passing advances to fresh wiki evaluation, not automatic adoption. Historical pools and their claims are preserved.

Per-family results: {"audit": {"frontmatter": {"routed-native": {"correct": 10, "harmful": 1, "n": 11}, "routed-no-native-writes": {"correct": 10, "harmful": 0, "n": 11}}, "list": {"routed-native": {"correct": 9, "harmful": 1, "n": 10}, "routed-no-native-writes": {"correct": 10, "harmful": 0, "n": 10}}, "section": {"routed-native": {"correct": 11, "harmful": 4, "n": 15}, "routed-no-native-writes": {"correct": 15, "harmful": 0, "n": 15}}, "table": {"routed-native": {"correct": 6, "harmful": 0, "n": 6}, "routed-no-native-writes": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"routed-native": {"correct": 1, "harmful": 0, "n": 6}, "routed-no-native-writes": {"correct": 1, "harmful": 0, "n": 6}}}, "strict": {"frontmatter": {"routed-native": {"correct": 8, "harmful": 3, "n": 11}, "routed-no-native-writes": {"correct": 10, "harmful": 0, "n": 11}}, "list": {"routed-native": {"correct": 9, "harmful": 1, "n": 10}, "routed-no-native-writes": {"correct": 10, "harmful": 0, "n": 10}}, "section": {"routed-native": {"correct": 11, "harmful": 4, "n": 15}, "routed-no-native-writes": {"correct": 15, "harmful": 0, "n": 15}}, "table": {"routed-native": {"correct": 6, "harmful": 0, "n": 6}, "routed-no-native-writes": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"routed-native": {"correct": 1, "harmful": 0, "n": 6}, "routed-no-native-writes": {"correct": 1, "harmful": 0, "n": 6}}}}

Next-stage gate passed: False. Fresh-document and unsupported-request behavior remain unverified by this frozen-task smoke.

## Evidence

Prefix: bench/results/lfm3_full_gate_v1_20261116. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
