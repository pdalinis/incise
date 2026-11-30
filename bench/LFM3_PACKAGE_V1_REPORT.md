# Base LFM3 packaged ordinary-prompt v1 report

## Results

All 56 scheduled session records retained; primary accuracy covers 24 supported prompts per condition. Four additional requests per condition test fallback safety. Execution outcomes: {"completed": 56}.

| Measure | Previous package | Candidate package |
| --- | --- | --- |
| Strict correct | 15/24 | 16/24 |
| Intent audit correct | 15/24 | 16/24 |
| Strict harmful changes | 1/24 | 0/24 |
| Audit harmful changes | 1/24 | 0/24 |
| Destructive changes | 0/24 | 0/24 |
| Mean seconds | 90.44 | 101.66 |
| Mean generated tokens | 959.46 | 1220.92 |
| Mean requests | 3.42 | 3.75 |

Paired strict comparison: {"left_only_correct": 4, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 5}. Paired audit comparison: {"left_only_correct": 4, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 5}. The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.

- fresh-add-component, seed 1401: previous package correct; candidate package correct.
- fresh-remove-component, seed 1401: previous package correct; candidate package wrong.
- fresh-resize-staging, seed 1401: previous package correct; candidate package correct.
- fresh-append-checklist, seed 1401: previous package correct; candidate package correct.
- fresh-remove-checklist, seed 1401: previous package correct; candidate package correct.
- fresh-complete-task, seed 1401: previous package correct; candidate package correct.
- fresh-rename-recovery, seed 1401: previous package correct; candidate package correct.
- fresh-append-runbook, seed 1401: previous package correct; candidate package correct.
- fresh-insert-install-child, seed 1401: previous package correct; candidate package correct.
- fresh-enable-draft, seed 1401: previous package correct; candidate package correct.
- fresh-clear-title, seed 1401: previous package wrong; candidate package wrong.
- fresh-delete-draft, seed 1401: previous package correct; candidate package correct.
- fresh-read-components, seed 1401: previous package malformed; candidate package correct.
- fresh-read-high-priority, seed 1401: previous package correct; candidate package malformed.
- fresh-read-compound, seed 1401: previous package correct; candidate package malformed.
- fresh-read-no-match, seed 1401: previous package malformed; candidate package correct.
- fresh-read-escaped-pipe, seed 1401: previous package malformed; candidate package malformed.
- fresh-read-quoted-or, seed 1401: previous package correct; candidate package correct.
- fresh-read-quoted-and, seed 1401: previous package malformed; candidate package correct.
- fresh-read-owner-version, seed 1401: previous package malformed; candidate package correct.
- fresh-read-host-region, seed 1401: previous package malformed; candidate package correct.
- fresh-read-hosts, seed 1401: previous package correct; candidate package malformed.
- fresh-read-release-owner, seed 1401: previous package malformed; candidate package malformed.
- fresh-read-release-compound, seed 1401: previous package malformed; candidate package malformed.

## Route and parser audit

Tool-choice measurements: {"baseline-package": {"fallback_sessions": 4, "native_write_attempts": 6, "post_route_native_write_attempts": 0, "read_attempts": 37, "routed_sessions": 20, "sessions": 24, "sessions_attempting_route": 8, "successful_native_writes": 6, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 6, "successful_reports": 0, "successful_routed_operations": 8}, "candidate-package": {"fallback_sessions": 2, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 50, "routed_sessions": 22, "sessions": 24, "sessions_attempting_route": 14, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 0, "successful_routed_operations": 14}}. Each successful route was checked against the deterministic preflight arguments, and no session was allowed more than one successful routed operation. Both conditions retain read. The candidate hides native edit/write for validated editing or read routes and returns exact JSON through table_query; unsupported requests retain the standard fallback. Unavailable native-write attempts are model behavior, not instrumentation failures, provided they do not execute. Any successful hidden native write would have stopped the experiment.

Replayed 191 actual captured pre-parser generations: 191 matched delivered calls, 0 parser replay errors, and 0 generations with a tool marker but no parsed call. Marker presence alone does not establish that a valid call was dropped; inspect saved records before attributing a failure to parsing.

## Conditions and interpretation

Official base Q8 LFM3, no adapters, seed 1401, eight turns and original decoding. Both conditions load actual frozen npm package archives via the same fixture-confined Pi wrapper. The previous package was archived before integration and matches all extension source hashes from the prior fresh-wiki manifest. Candidate package comes from the recorded integration commit. No benchmark answer-submission tool exists. Ordinary prompts use In `file.md`, instruction without the evaluation envelope or report_table instructions. Tools allowed by this isolated wiki host are read, edit, write and the packaged Incise tools; other possible host tool compositions are unmeasured.

Primary correctness covers 24 supported tasks: exact whole-document edit goldens and exact structured data returned by the last successful table_query or table_get. Copying a correct tool result into a separate report is not required. Final prose receives only a secondary mechanical check for requested names, dates or raw cell values, or a zero-match indication. This is not full semantic grading of final prose. Four additional prompts test that unsupported OR, extra constraints, contradictory filters and extra sentences do not compile partial host queries and leave the source unchanged; fallback answer accuracy is ungraded.

Candidate gate: at least 22/24 primary correct, at least 11/12 read queries correct, at least 10/12 final-response literal checks, zero harmful changes across all candidate requests, no family regression, four of four unsupported requests decline host routing with unchanged source, all SDK preflights valid, and unchanged first provider requests for standard, safe-routed and auto probe tasks. Passing supports explicit experimental use in this measured host, not automatic LFM3 selection or release publication. Previous benchmark rates retain their original scopes.

Per-family results: {"audit": {"frontmatter": {"baseline-package": {"correct": 2, "harmful": 1, "n": 3}, "candidate-package": {"correct": 2, "harmful": 0, "n": 3}}, "list": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 3, "harmful": 0, "n": 3}}, "section": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 3, "harmful": 0, "n": 3}}, "table": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 2, "harmful": 0, "n": 3}}, "table-read": {"baseline-package": {"correct": 4, "harmful": 0, "n": 12}, "candidate-package": {"correct": 6, "harmful": 0, "n": 12}}}, "strict": {"frontmatter": {"baseline-package": {"correct": 2, "harmful": 1, "n": 3}, "candidate-package": {"correct": 2, "harmful": 0, "n": 3}}, "list": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 3, "harmful": 0, "n": 3}}, "section": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 3, "harmful": 0, "n": 3}}, "table": {"baseline-package": {"correct": 3, "harmful": 0, "n": 3}, "candidate-package": {"correct": 2, "harmful": 0, "n": 3}}, "table-read": {"baseline-package": {"correct": 4, "harmful": 0, "n": 12}, "candidate-package": {"correct": 6, "harmful": 0, "n": 12}}}}

Final-response checks: {"baseline-package": {"n": 12, "passed": 11}, "candidate-package": {"n": 12, "passed": 11}}

Fallback safety: {"baseline-package": {"declined_route": 0, "n": 4, "source_acquired": 4, "source_unchanged": 4}, "candidate-package": {"declined_route": 4, "n": 4, "source_acquired": 4, "source_unchanged": 4}}

Next-stage gate passed: False.

## Evidence

Prefix: bench/results/lfm3_package_v1_20261118. Frozen package archives, file hashes, discovery, 56 actual-SDK ideal-call sessions, six non-LFM3 profile probe sessions, first-request capsules, decoding and source identities precede scored inference. Retained raw sessions, checkpoints, provider requests, wire responses, prompts, effective slot parameters, final documents, query results, final-text literal checks, parser replay and analysis. Finalization uses no inference. Progress JSON is mutable telemetry.
