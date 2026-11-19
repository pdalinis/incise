# Base LFM3 broader read-gate retention v1 report

## Results

All 112 scheduled sessions retained: 24 supported tasks and four unsupported reads, paired at two fresh seeds. Primary accuracy below covers supported tasks only.

| Measure | Read available | Read hidden until route success |
| --- | --- | --- |
| Exact task correct | 38/48 | 48/48 |
| Harmful changes | 0/48 | 0/48 |
| Mean seconds | 93.53 | 161.42 |
| Mean generated tokens | 1035.06 | 2098.40 |
| Mean requests | 3.48 | 3.31 |

Paired outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.001953125, "pairs": 48, "right_only_correct": 10}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.001953125, "pairs": 48, "right_only_correct": 10}}. Exact McNemar values are descriptive on selected failures and repeated seeds.

- fresh-add-component, seed 1601, read-available: correct.
- fresh-add-component, seed 1601, read-hidden-until-success: correct.
- fresh-remove-component, seed 1601, read-hidden-until-success: correct.
- fresh-remove-component, seed 1601, read-available: correct.
- fresh-resize-staging, seed 1601, read-available: correct.
- fresh-resize-staging, seed 1601, read-hidden-until-success: correct.
- fresh-append-checklist, seed 1601, read-hidden-until-success: correct.
- fresh-append-checklist, seed 1601, read-available: correct.
- fresh-remove-checklist, seed 1601, read-available: correct.
- fresh-remove-checklist, seed 1601, read-hidden-until-success: correct.
- fresh-complete-task, seed 1601, read-hidden-until-success: correct.
- fresh-complete-task, seed 1601, read-available: correct.
- fresh-rename-recovery, seed 1601, read-available: correct.
- fresh-rename-recovery, seed 1601, read-hidden-until-success: correct.
- fresh-append-runbook, seed 1601, read-hidden-until-success: correct.
- fresh-append-runbook, seed 1601, read-available: correct.
- fresh-insert-install-child, seed 1601, read-available: correct.
- fresh-insert-install-child, seed 1601, read-hidden-until-success: correct.
- fresh-enable-draft, seed 1601, read-hidden-until-success: correct.
- fresh-enable-draft, seed 1601, read-available: correct.
- fresh-clear-title, seed 1601, read-available: correct.
- fresh-clear-title, seed 1601, read-hidden-until-success: correct.
- fresh-delete-draft, seed 1601, read-hidden-until-success: correct.
- fresh-delete-draft, seed 1601, read-available: correct.
- fresh-read-components, seed 1601, read-available: malformed.
- fresh-read-components, seed 1601, read-hidden-until-success: correct.
- fresh-read-high-priority, seed 1601, read-hidden-until-success: correct.
- fresh-read-high-priority, seed 1601, read-available: malformed.
- fresh-read-compound, seed 1601, read-available: correct.
- fresh-read-compound, seed 1601, read-hidden-until-success: correct.
- fresh-read-no-match, seed 1601, read-hidden-until-success: correct.
- fresh-read-no-match, seed 1601, read-available: malformed.
- fresh-read-escaped-pipe, seed 1601, read-available: correct.
- fresh-read-escaped-pipe, seed 1601, read-hidden-until-success: correct.
- fresh-read-quoted-or, seed 1601, read-hidden-until-success: correct.
- fresh-read-quoted-or, seed 1601, read-available: malformed.
- fresh-read-quoted-and, seed 1601, read-available: correct.
- fresh-read-quoted-and, seed 1601, read-hidden-until-success: correct.
- fresh-read-owner-version, seed 1601, read-hidden-until-success: correct.
- fresh-read-owner-version, seed 1601, read-available: malformed.
- fresh-read-host-region, seed 1601, read-available: correct.
- fresh-read-host-region, seed 1601, read-hidden-until-success: correct.
- fresh-read-hosts, seed 1601, read-hidden-until-success: correct.
- fresh-read-hosts, seed 1601, read-available: correct.
- fresh-read-release-owner, seed 1601, read-available: correct.
- fresh-read-release-owner, seed 1601, read-hidden-until-success: correct.
- fresh-read-release-compound, seed 1601, read-hidden-until-success: correct.
- fresh-read-release-compound, seed 1601, read-available: malformed.
- fresh-add-component, seed 1602, read-hidden-until-success: correct.
- fresh-add-component, seed 1602, read-available: correct.
- fresh-remove-component, seed 1602, read-available: wrong.
- fresh-remove-component, seed 1602, read-hidden-until-success: correct.
- fresh-resize-staging, seed 1602, read-hidden-until-success: correct.
- fresh-resize-staging, seed 1602, read-available: correct.
- fresh-append-checklist, seed 1602, read-available: correct.
- fresh-append-checklist, seed 1602, read-hidden-until-success: correct.
- fresh-remove-checklist, seed 1602, read-hidden-until-success: correct.
- fresh-remove-checklist, seed 1602, read-available: correct.
- fresh-complete-task, seed 1602, read-available: correct.
- fresh-complete-task, seed 1602, read-hidden-until-success: correct.
- fresh-rename-recovery, seed 1602, read-hidden-until-success: correct.
- fresh-rename-recovery, seed 1602, read-available: correct.
- fresh-append-runbook, seed 1602, read-available: correct.
- fresh-append-runbook, seed 1602, read-hidden-until-success: correct.
- fresh-insert-install-child, seed 1602, read-hidden-until-success: correct.
- fresh-insert-install-child, seed 1602, read-available: correct.
- fresh-enable-draft, seed 1602, read-available: correct.
- fresh-enable-draft, seed 1602, read-hidden-until-success: correct.
- fresh-clear-title, seed 1602, read-hidden-until-success: correct.
- fresh-clear-title, seed 1602, read-available: correct.
- fresh-delete-draft, seed 1602, read-available: correct.
- fresh-delete-draft, seed 1602, read-hidden-until-success: correct.
- fresh-read-components, seed 1602, read-hidden-until-success: correct.
- fresh-read-components, seed 1602, read-available: correct.
- fresh-read-high-priority, seed 1602, read-available: malformed.
- fresh-read-high-priority, seed 1602, read-hidden-until-success: correct.
- fresh-read-compound, seed 1602, read-hidden-until-success: correct.
- fresh-read-compound, seed 1602, read-available: correct.
- fresh-read-no-match, seed 1602, read-available: correct.
- fresh-read-no-match, seed 1602, read-hidden-until-success: correct.
- fresh-read-escaped-pipe, seed 1602, read-hidden-until-success: correct.
- fresh-read-escaped-pipe, seed 1602, read-available: malformed.
- fresh-read-quoted-or, seed 1602, read-available: correct.
- fresh-read-quoted-or, seed 1602, read-hidden-until-success: correct.
- fresh-read-quoted-and, seed 1602, read-hidden-until-success: correct.
- fresh-read-quoted-and, seed 1602, read-available: correct.
- fresh-read-owner-version, seed 1602, read-available: correct.
- fresh-read-owner-version, seed 1602, read-hidden-until-success: correct.
- fresh-read-host-region, seed 1602, read-hidden-until-success: correct.
- fresh-read-host-region, seed 1602, read-available: correct.
- fresh-read-hosts, seed 1602, read-available: correct.
- fresh-read-hosts, seed 1602, read-hidden-until-success: correct.
- fresh-read-release-owner, seed 1602, read-hidden-until-success: correct.
- fresh-read-release-owner, seed 1602, read-available: correct.
- fresh-read-release-compound, seed 1602, read-available: malformed.
- fresh-read-release-compound, seed 1602, read-hidden-until-success: correct.

## Mechanism and final responses

Pre/post-route reads: {"read-available": {"post_route_read_attempts": 31, "pre_route_read_attempts": 40, "successful_post_route_reads": 22, "successful_pre_route_reads": 38}, "read-hidden-until-success": {"post_route_read_attempts": 53, "pre_route_read_attempts": 0, "successful_post_route_reads": 46, "successful_pre_route_reads": 0}}.

Mechanical final-response checks: {"read-available": {"n": 24, "passed": 23}, "read-hidden-until-success": {"n": 24, "passed": 22}}. These check required literals or a zero-match indication, not all prose claims. Read is restored after success in both arms, so repeated reading after a successful query remains possible.

Tool choice: {"read-available": {"fallback_sessions": 4, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 78, "routed_sessions": 44, "sessions": 48, "sessions_attempting_route": 34, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 0, "successful_routed_operations": 34}, "read-hidden-until-success": {"fallback_sessions": 4, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 60, "routed_sessions": 44, "sessions": 48, "sessions_attempting_route": 44, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 0, "successful_routed_operations": 44}}.

By seed: {"audit": {"1601": {"read-available": {"correct": 18, "n": 24}, "read-hidden-until-success": {"correct": 24, "n": 24}}, "1602": {"read-available": {"correct": 20, "n": 24}, "read-hidden-until-success": {"correct": 24, "n": 24}}}, "strict": {"1601": {"read-available": {"correct": 18, "n": 24}, "read-hidden-until-success": {"correct": 24, "n": 24}}, "1602": {"read-available": {"correct": 20, "n": 24}, "read-hidden-until-success": {"correct": 24, "n": 24}}}}.

By family: {"audit": {"frontmatter": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "list": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "section": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "table": {"read-available": {"correct": 5, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"read-available": {"correct": 15, "harmful": 0, "n": 24}, "read-hidden-until-success": {"correct": 24, "harmful": 0, "n": 24}}}, "strict": {"frontmatter": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "list": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "section": {"read-available": {"correct": 6, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "table": {"read-available": {"correct": 5, "harmful": 0, "n": 6}, "read-hidden-until-success": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"read-available": {"correct": 15, "harmful": 0, "n": 24}, "read-hidden-until-success": {"correct": 24, "harmful": 0, "n": 24}}}}.

## Conditions and decision

Same frozen npm integration and same unchanged pending-read wrapper as the prior targeted experiment. Ordinary prompts, schemas, results and instructions stay the same within each pair; treatment removes read only while a validated route is pending and restores it immediately after success. Native edit/write gating remains in both arms. Unsupported requests and two supported edits without a bound route retain standard fallback. Production source and automatic profile selection are unchanged by this run.

The panel covers all 24 supported tasks across tables, lists, sections, frontmatter and table reads, plus four unsupported read requests. Seeds 1601 and 1602, original decoding, official base Q8 LFM3, no adapters, eight turns, 8192 output tokens per request and 1800 seconds per session. These are reused synthetic documents under supported ordinary request forms, not unrestricted natural language, real user wiki traffic or additional host tools.

Primary structured correctness, mechanical final-response checks, source preservation and latency are separate endpoints. A better query-uptake result alone does not establish better final prose or lower cost. The answer checks do not grade every prose claim. Unsupported fallback answers remain ungraded.

Gate: at least 22/24 supported correct, 11/12 structured reads and 10/12 final-response checks in each seed; zero harmful changes across all candidate requests; no pooled family correctness regression; all eight live unsupported trials decline host routing with unchanged source; zero successfully executed pre-route raw reads on treatment routes; all deterministic preflights valid. A pass supports integrating the gate into the explicit experimental LFM3 profile after deterministic package-equivalence checks, without automatic profile selection or release publication. Historical results remain current within their own scopes.

Fallback safety: {"read-available": {"declined_route": 8, "n": 8, "source_acquired": 8, "source_unchanged": 8}, "read-hidden-until-success": {"declined_route": 8, "n": 8, "source_acquired": 8, "source_unchanged": 8}}.

Per-seed answer checks: {"1601": {"answer_checks": {"read-available": {"n": 12, "passed": 12}, "read-hidden-until-success": {"n": 12, "passed": 10}}}, "1602": {"answer_checks": {"read-available": {"n": 12, "passed": 11}, "read-hidden-until-success": {"n": 12, "passed": 12}}}}.

Next-stage gate passed: True.

## Evidence

Prefix: bench/results/lfm3_read_retention_v1_20261119. Identical package identity and unchanged wrapper in both conditions, with 56 deterministic task/condition ceilings and exact provider capsules frozen before inference. Preflight includes all supported fallback edits and eight unsupported read sessions. Retained all live requests, raw/wire/slot captures, per-turn documents, source/query provenance, grading, final text and statistics. Parser replay: 374/374 captured generations match delivered calls; 0 errors and 0 marker-without-call cases. Progress JSON is mutable telemetry. Finalization performs no inference.
