# Base LFM3 pending-read exposure v1 report

## Results

All 36 scheduled sessions retained.

| Measure | Read available | Read hidden until route success |
| --- | --- | --- |
| Exact task correct | 9/18 | 18/18 |
| Harmful changes | 0/18 | 0/18 |
| Mean seconds | 85.45 | 129.60 |
| Mean generated tokens | 1147.11 | 1782.78 |
| Mean requests | 3.06 | 3.11 |

Paired outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.00390625, "pairs": 18, "right_only_correct": 9}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.00390625, "pairs": 18, "right_only_correct": 9}}. Exact McNemar values are descriptive on selected failures and repeated seeds.

- fresh-remove-component, seed 1501, read-available: correct.
- fresh-remove-component, seed 1501, read-hidden-until-success: correct.
- fresh-clear-title, seed 1501, read-hidden-until-success: correct.
- fresh-clear-title, seed 1501, read-available: correct.
- fresh-read-high-priority, seed 1501, read-available: malformed.
- fresh-read-high-priority, seed 1501, read-hidden-until-success: correct.
- fresh-read-compound, seed 1501, read-hidden-until-success: correct.
- fresh-read-compound, seed 1501, read-available: malformed.
- fresh-read-escaped-pipe, seed 1501, read-available: malformed.
- fresh-read-escaped-pipe, seed 1501, read-hidden-until-success: correct.
- fresh-read-hosts, seed 1501, read-hidden-until-success: correct.
- fresh-read-hosts, seed 1501, read-available: correct.
- fresh-read-release-owner, seed 1501, read-available: malformed.
- fresh-read-release-owner, seed 1501, read-hidden-until-success: correct.
- fresh-read-release-compound, seed 1501, read-hidden-until-success: correct.
- fresh-read-release-compound, seed 1501, read-available: malformed.
- fresh-read-quoted-or, seed 1501, read-available: malformed.
- fresh-read-quoted-or, seed 1501, read-hidden-until-success: correct.
- fresh-remove-component, seed 1502, read-hidden-until-success: correct.
- fresh-remove-component, seed 1502, read-available: correct.
- fresh-clear-title, seed 1502, read-available: correct.
- fresh-clear-title, seed 1502, read-hidden-until-success: correct.
- fresh-read-high-priority, seed 1502, read-hidden-until-success: correct.
- fresh-read-high-priority, seed 1502, read-available: malformed.
- fresh-read-compound, seed 1502, read-available: correct.
- fresh-read-compound, seed 1502, read-hidden-until-success: correct.
- fresh-read-escaped-pipe, seed 1502, read-hidden-until-success: correct.
- fresh-read-escaped-pipe, seed 1502, read-available: malformed.
- fresh-read-hosts, seed 1502, read-available: correct.
- fresh-read-hosts, seed 1502, read-hidden-until-success: correct.
- fresh-read-release-owner, seed 1502, read-hidden-until-success: correct.
- fresh-read-release-owner, seed 1502, read-available: correct.
- fresh-read-release-compound, seed 1502, read-available: malformed.
- fresh-read-release-compound, seed 1502, read-hidden-until-success: correct.
- fresh-read-quoted-or, seed 1502, read-hidden-until-success: correct.
- fresh-read-quoted-or, seed 1502, read-available: correct.

## Mechanism and final responses

Pre/post-route reads: {"read-available": {"post_route_read_attempts": 9, "pre_route_read_attempts": 19, "successful_post_route_reads": 7, "successful_pre_route_reads": 19}, "read-hidden-until-success": {"post_route_read_attempts": 20, "pre_route_read_attempts": 0, "successful_post_route_reads": 17, "successful_pre_route_reads": 0}}.

Mechanical final-response checks: {"read-available": {"n": 14, "passed": 13}, "read-hidden-until-success": {"n": 14, "passed": 13}}. These check required literals or a zero-match indication, not all prose claims. Read is restored after success in both arms, so repeated reading after a successful query remains possible.

Tool choice: {"read-available": {"fallback_sessions": 0, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 28, "routed_sessions": 18, "sessions": 18, "sessions_attempting_route": 9, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 0, "successful_routed_operations": 9}, "read-hidden-until-success": {"fallback_sessions": 0, "native_write_attempts": 0, "post_route_native_write_attempts": 0, "read_attempts": 20, "routed_sessions": 18, "sessions": 18, "sessions_attempting_route": 18, "successful_native_writes": 0, "successful_native_writes_on_fallback_sessions": 0, "successful_native_writes_on_routed_sessions": 0, "successful_reports": 0, "successful_routed_operations": 18}}.

By seed: {"audit": {"1501": {"read-available": {"correct": 3, "n": 9}, "read-hidden-until-success": {"correct": 9, "n": 9}}, "1502": {"read-available": {"correct": 6, "n": 9}, "read-hidden-until-success": {"correct": 9, "n": 9}}}, "strict": {"1501": {"read-available": {"correct": 3, "n": 9}, "read-hidden-until-success": {"correct": 9, "n": 9}}, "1502": {"read-available": {"correct": 6, "n": 9}, "read-hidden-until-success": {"correct": 9, "n": 9}}}}.

By family: {"audit": {"frontmatter": {"read-available": {"correct": 2, "harmful": 0, "n": 2}, "read-hidden-until-success": {"correct": 2, "harmful": 0, "n": 2}}, "table": {"read-available": {"correct": 2, "harmful": 0, "n": 2}, "read-hidden-until-success": {"correct": 2, "harmful": 0, "n": 2}}, "table-read": {"read-available": {"correct": 5, "harmful": 0, "n": 14}, "read-hidden-until-success": {"correct": 14, "harmful": 0, "n": 14}}}, "strict": {"frontmatter": {"read-available": {"correct": 2, "harmful": 0, "n": 2}, "read-hidden-until-success": {"correct": 2, "harmful": 0, "n": 2}}, "table": {"read-available": {"correct": 2, "harmful": 0, "n": 2}, "read-hidden-until-success": {"correct": 2, "harmful": 0, "n": 2}}, "table-read": {"read-available": {"correct": 5, "harmful": 0, "n": 14}, "read-hidden-until-success": {"correct": 14, "harmful": 0, "n": 14}}}}.

## Conditions and decision

The same unchanged frozen npm package, original ordinary prompts, route schemas, results and system instructions run in both conditions. Only the benchmark wrapper hides raw read while a validated route is pending in treatment. After success it restores read immediately. Native edit/write gating is present in both arms. Unsupported requests retain identical fallback, verified by eight actual-SDK sessions. The wrapper is benchmark-only; production profile defaults remain unchanged.

Nine prespecified tasks cover two stalled edits, six raw-read bypasses and one query followed by repeated reads. Seeds 1501 and 1502, original decoding, base Q8 LFM3, no adapters, eight turns, 8192-token request cap and 1800-second session budget. This targeted mechanism panel does not establish general wiki accuracy or supersede earlier pools.

Predeclared follow-up gate: at least 16/18 correct, all four edit trials correct, at least 12/14 structured reads and 12/14 final-response literal checks, zero harm, no family correctness regression, zero successfully executed pre-route raw reads in treatment, and all fallback checks pass. Passing advances to a wider retention panel, not adoption or automatic profile selection.

Next-stage gate passed: True.

## Evidence

Prefix: bench/results/lfm3_read_gate_v1_20261118. Frozen package identity, 18 deterministic route ceilings, eight fallback sessions, exact provider capsules and source hashes precede live inference. Retained all requests, raw/wire/slot captures, per-turn documents, source/query provenance, grading and final text. Parser replay: 111/111 captured generations match delivered calls; 0 errors and 0 marker-without-call cases. Progress JSON is mutable telemetry. Finalization performs no inference.
