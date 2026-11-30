# Base LFM3 combined full-composition v1 report

## Results

All 96 scheduled session records retained. Execution outcomes: {"completed": 96}.

| Measure | Current gated | Gated plus host reports |
| --- | --- | --- |
| Strict correct | 42/48 | 45/48 |
| Intent audit correct | 42/48 | 45/48 |
| Strict harmful changes | 0/48 | 0/48 |
| Audit harmful changes | 0/48 | 0/48 |
| Destructive changes | 0/48 | 0/48 |
| Mean seconds | 194.37 | 179.73 |
| Mean generated tokens | 2161.71 | 2066.08 |
| Mean requests | 5.29 | 4.96 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.25, "pairs": 48, "right_only_correct": 3}. Paired audit comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.25, "pairs": 48, "right_only_correct": 3}. The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.

- add-row-aligned-short, seed 1201: current gated correct; combined correct.
- add-row-aligned-repad, seed 1201: current gated correct; combined correct.
- add-row-ragged, seed 1201: current gated correct; combined correct.
- add-row-alignment-markers, seed 1201: current gated correct; combined correct.
- delete-row-aligned, seed 1201: current gated wrong; combined wrong.
- update-cell-multi-table, seed 1201: current gated correct; combined correct.
- add-item-tight-dash, seed 1201: current gated correct; combined correct.
- add-item-nested-asterisk, seed 1201: current gated correct; combined correct.
- add-item-loose, seed 1201: current gated correct; combined correct.
- add-item-ordered-renumber, seed 1201: current gated correct; combined correct.
- add-item-ordered-all-ones, seed 1201: current gated correct; combined correct.
- add-item-paren-delimiter, seed 1201: current gated correct; combined correct.
- add-item-mixed-markers, seed 1201: current gated correct; combined correct.
- remove-item-non-sequential, seed 1201: current gated correct; combined correct.
- check-task-nested, seed 1201: current gated correct; combined correct.
- remove-item-mixed, seed 1201: current gated correct; combined correct.
- insert-release-at-top, seed 1201: current gated correct; combined correct.
- insert-subsection-last, seed 1201: current gated correct; combined correct.
- append-hotfix-note, seed 1201: current gated correct; combined correct.
- rename-setext, seed 1201: current gated correct; combined correct.
- rename-closed-atx, seed 1201: current gated correct; combined correct.
- delete-install-macos, seed 1201: current gated correct; combined correct.
- promote-api, seed 1201: current gated correct; combined correct.
- replace-install-preamble, seed 1201: current gated correct; combined correct.
- notes-second-ordinal, seed 1201: current gated correct; combined correct.
- append-after-fence, seed 1201: current gated correct; combined correct.
- append-atx-line, seed 1201: current gated correct; combined correct.
- append-macos-note, seed 1201: current gated correct; combined correct.
- replace-linux-body, seed 1201: current gated correct; combined correct.
- insert-nested-ratelimits, seed 1201: current gated correct; combined correct.
- insert-troubleshooting, seed 1201: current gated correct; combined correct.
- set-build-jobs, seed 1201: current gated correct; combined correct.
- set-build-target, seed 1201: current gated wrong; combined wrong.
- set-dana-role, seed 1201: current gated correct; combined correct.
- add-build-cache, seed 1201: current gated correct; combined correct.
- clear-title, seed 1201: current gated wrong; combined wrong.
- delete-draft, seed 1201: current gated correct; combined correct.
- delete-build, seed 1201: current gated correct; combined correct.
- set-draft-true, seed 1201: current gated correct; combined correct.
- release-bump, seed 1201: current gated correct; combined correct.
- create-on-absent, seed 1201: current gated correct; combined correct.
- fill-empty, seed 1201: current gated correct; combined correct.
- get-whole-table, seed 1201: current gated correct; combined correct.
- get-filter-one-column, seed 1201: current gated misreported; combined correct.
- get-filter-two-columns, seed 1201: current gated correct; combined correct.
- get-filter-no-match, seed 1201: current gated misreported; combined correct.
- get-ordinal-table, seed 1201: current gated correct; combined correct.
- get-escaped-cell, seed 1201: current gated misreported; combined correct.

## Route and parser audit

Tool-choice measurements: {"combined": {"fallback_sessions": 7, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 153, "routed_sessions": 41, "sessions": 48, "sessions_attempting_route": 38, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 6, "successful_routed_mutations": 38}, "current-gated": {"fallback_sessions": 7, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 152, "routed_sessions": 41, "sessions": 48, "sessions_attempting_route": 38, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 6, "successful_routed_mutations": 38}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. Both conditions retain read and hide native edit/write when a validated editing route exists. Treatment adds the read-only host query/report interface; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 492 actual captured pre-parser generations: 492 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Base Q8 LFM3, no adapters, all 48 frozen tasks at fresh seed 1201, eight turns and original decoding. Both arms use the same gated lfm3-routed editor and original release-route instruction. Editing first requests are byte-identical between arms. The six read requests differ only in tool exposure and host-query system instructions: current-gated retains model-generated queries and reports; combined uses the previously frozen host query/report interface. Structured reports must be submitted by a successful model tool invocation. Final free-form prose is not graded.

The strict and supplemental intent-audited grades are both reported. Predeclared next-stage gate: at least 45/48 intent-audited correct with zero audited harmful changes and no audited correctness regression in any family. Passing advances to fresh wiki evaluation, not automatic adoption. Historical pools and their claims remain current within their original scope. This experiment measures retention plus the read-interface bundle; it does not isolate individual read mechanisms.

Per-family results: {"audit": {"frontmatter": {"combined": {"correct": 9, "harmful": 0, "n": 11}, "current-gated": {"correct": 9, "harmful": 0, "n": 11}}, "list": {"combined": {"correct": 10, "harmful": 0, "n": 10}, "current-gated": {"correct": 10, "harmful": 0, "n": 10}}, "section": {"combined": {"correct": 15, "harmful": 0, "n": 15}, "current-gated": {"correct": 15, "harmful": 0, "n": 15}}, "table": {"combined": {"correct": 5, "harmful": 0, "n": 6}, "current-gated": {"correct": 5, "harmful": 0, "n": 6}}, "table-read": {"combined": {"correct": 6, "harmful": 0, "n": 6}, "current-gated": {"correct": 3, "harmful": 0, "n": 6}}}, "strict": {"frontmatter": {"combined": {"correct": 9, "harmful": 0, "n": 11}, "current-gated": {"correct": 9, "harmful": 0, "n": 11}}, "list": {"combined": {"correct": 10, "harmful": 0, "n": 10}, "current-gated": {"correct": 10, "harmful": 0, "n": 10}}, "section": {"combined": {"correct": 15, "harmful": 0, "n": 15}, "current-gated": {"correct": 15, "harmful": 0, "n": 15}}, "table": {"combined": {"correct": 5, "harmful": 0, "n": 6}, "current-gated": {"correct": 5, "harmful": 0, "n": 6}}, "table-read": {"combined": {"correct": 6, "harmful": 0, "n": 6}, "current-gated": {"correct": 3, "harmful": 0, "n": 6}}}}

Next-stage gate passed: True. Fresh-document generalization and unsupported queries remain unverified by this frozen-task smoke.

## Evidence

Prefix: bench/results/lfm3_combined_full_v1_20261117. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
