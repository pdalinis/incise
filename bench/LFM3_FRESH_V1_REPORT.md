# Base LFM3 fresh synthetic wiki v1 report

## Results

All 48 scheduled session records retained. Execution outcomes: {"completed": 48}.

| Measure | Current gated | Gated plus host reports |
| --- | --- | --- |
| Strict correct | 16/24 | 24/24 |
| Intent audit correct | 16/24 | 24/24 |
| Strict harmful changes | 0/24 | 0/24 |
| Audit harmful changes | 0/24 | 0/24 |
| Destructive changes | 0/24 | 0/24 |
| Mean seconds | 235.11 | 147.43 |
| Mean generated tokens | 2493.50 | 1764.83 |
| Mean requests | 4.79 | 3.96 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.0078125, "pairs": 24, "right_only_correct": 8}. Paired audit comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.0078125, "pairs": 24, "right_only_correct": 8}. The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.

- fresh-add-component, seed 1301: current gated correct; combined correct.
- fresh-remove-component, seed 1301: current gated correct; combined correct.
- fresh-resize-staging, seed 1301: current gated correct; combined correct.
- fresh-append-checklist, seed 1301: current gated correct; combined correct.
- fresh-remove-checklist, seed 1301: current gated correct; combined correct.
- fresh-complete-task, seed 1301: current gated correct; combined correct.
- fresh-rename-recovery, seed 1301: current gated correct; combined correct.
- fresh-append-runbook, seed 1301: current gated correct; combined correct.
- fresh-insert-install-child, seed 1301: current gated correct; combined correct.
- fresh-enable-draft, seed 1301: current gated correct; combined correct.
- fresh-clear-title, seed 1301: current gated correct; combined correct.
- fresh-delete-draft, seed 1301: current gated correct; combined correct.
- fresh-read-components, seed 1301: current gated correct; combined correct.
- fresh-read-high-priority, seed 1301: current gated misreported; combined correct.
- fresh-read-compound, seed 1301: current gated correct; combined correct.
- fresh-read-no-match, seed 1301: current gated misreported; combined correct.
- fresh-read-escaped-pipe, seed 1301: current gated misreported; combined correct.
- fresh-read-quoted-or, seed 1301: current gated unfiltered; combined correct.
- fresh-read-quoted-and, seed 1301: current gated correct; combined correct.
- fresh-read-owner-version, seed 1301: current gated misreported; combined correct.
- fresh-read-host-region, seed 1301: current gated misreported; combined correct.
- fresh-read-hosts, seed 1301: current gated correct; combined correct.
- fresh-read-release-owner, seed 1301: current gated misreported; combined correct.
- fresh-read-release-compound, seed 1301: current gated misreported; combined correct.

## Route and parser audit

Tool-choice measurements: {"combined": {"fallback_sessions": 14, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 47, "routed_sessions": 10, "sessions": 24, "sessions_attempting_route": 10, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 12, "successful_routed_mutations": 10}, "current-gated": {"fallback_sessions": 14, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 36, "routed_sessions": 10, "sessions": 24, "sessions_attempting_route": 10, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 13, "successful_routed_mutations": 10}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed mutation. Both conditions retain read and hide native edit/write when a validated editing route exists. Treatment adds the read-only host query/report interface; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 210 actual captured pre-parser generations: 210 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Official base Q8 LFM3, no adapters, 24 new synthetic wiki tasks across three new documents at fresh seed 1301, eight turns and original decoding. Both arms use the same gated lfm3-routed editor. Editing first requests are identical between arms. The twelve read requests differ only in tool exposure and host-query system instructions. The combined candidate replaces partial predicate extraction with a whole-request parser and prevents simultaneous host-report execution. Supported grammar is deliberately narrow. Queries outside it retain the standard fallback. This panel measures new document content under recognized request forms, not unrestricted natural-language comprehension.

All 12 edit tasks use exact whole-document goldens independently matched between Rust CLI and Python oracle. Read grades compare exact source cells, heading, columns and counts. The model must invoke report_table successfully; final free-form prose is ungraded. No fresh task receives a supplemental relaxed audit rule.

Predeclared gate: at least 22/24 correct including at least 11/12 read tasks, zero harmful changes, no family correctness regression, and passing all deterministic boundary, stale-source, original-read retention and unsupported-query checks. Passing supports considering an explicit opt-in integration; it does not enable automatic routing or publish a release. Earlier frozen-task evidence remains current within its original scope.

Per-family results: {"audit": {"frontmatter": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "list": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "section": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "table": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "table-read": {"combined": {"correct": 12, "harmful": 0, "n": 12}, "current-gated": {"correct": 4, "harmful": 0, "n": 12}}}, "strict": {"frontmatter": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "list": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "section": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "table": {"combined": {"correct": 3, "harmful": 0, "n": 3}, "current-gated": {"correct": 3, "harmful": 0, "n": 3}}, "table-read": {"combined": {"correct": 12, "harmful": 0, "n": 12}, "current-gated": {"correct": 4, "harmful": 0, "n": 12}}}}

Next-stage gate passed: True.

## Evidence

CPU-only checks: 40 complete-query, ambiguity, stale-source and report guard cases; twelve original-read executor retention sessions and seven unsupported fallback sessions. These establish deterministic behavior, not model fallback accuracy. Prefix: bench/results/lfm3_fresh_v1_20261118. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
