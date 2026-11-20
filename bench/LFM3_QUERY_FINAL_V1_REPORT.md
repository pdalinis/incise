# Base LFM3 post-query closure v1 report

## Results

All 48 scheduled live sessions retained: twelve supported table reads at two paired fresh seeds.

| Measure | Read restored | Query final |
| --- | --- | --- |
| Exact structured query correct | 24/24 | 24/24 |
| Harmful changes | 0/24 | 0/24 |
| Mean seconds | 101.85 | 50.64 |
| Mean generated tokens | 1487.67 | 712.54 |
| Mean requests | 2.50 | 2.00 |

Final-response literal checks: {"query-final": {"n": 24, "passed": 18}, "read-restored": {"n": 24, "passed": 24}}.

Completed text responses: {"query-final": {"n": 24, "passed": 18}, "read-restored": {"n": 24, "passed": 24}}.

- fresh-read-components, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-components, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-compound, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-compound, seed 1701, query-final: correct; answer check False; final completion False.
- fresh-read-no-match, seed 1701, query-final: correct; answer check False; final completion False.
- fresh-read-no-match, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1701, query-final: correct; answer check False; final completion False.
- fresh-read-quoted-or, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1701, query-final: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1701, read-restored: correct; answer check True; final completion True.
- fresh-read-components, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-components, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-compound, seed 1702, query-final: correct; answer check False; final completion False.
- fresh-read-compound, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1702, query-final: correct; answer check False; final completion False.
- fresh-read-escaped-pipe, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1702, query-final: correct; answer check False; final completion False.
- fresh-read-quoted-and, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1702, query-final: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1702, read-restored: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1702, query-final: correct; answer check True; final completion True.

## Mechanism and validity

Read attempts/executions: {"query-final": {"post_route_read_attempts": 0, "pre_route_read_attempts": 0, "successful_post_route_reads": 0, "successful_pre_route_reads": 0}, "read-restored": {"post_route_read_attempts": 12, "pre_route_read_attempts": 0, "successful_post_route_reads": 10, "successful_pre_route_reads": 0}}.

By-seed answer checks: {"1701": {"query-final": {"n": 12, "passed": 9}, "read-restored": {"n": 12, "passed": 12}}, "1702": {"query-final": {"n": 12, "passed": 9}, "read-restored": {"n": 12, "passed": 12}}}.

By-seed exact query results: {"audit": {"1701": {"query-final": {"correct": 12, "n": 12}, "read-restored": {"correct": 12, "n": 12}}, "1702": {"query-final": {"correct": 12, "n": 12}, "read-restored": {"correct": 12, "n": 12}}}, "strict": {"1701": {"query-final": {"correct": 12, "n": 12}, "read-restored": {"correct": 12, "n": 12}}, "1702": {"query-final": {"correct": 12, "n": 12}, "read-restored": {"correct": 12, "n": 12}}}}.

Paired exact-query outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 0}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 0}}. Repeated seeds and reused synthetic documents limit generalization; statistical values are descriptive.

Parser replay: 108/108 generations match delivered calls; 0 errors. Missing tools keys were normalized to empty arrays only in parser-probe input for 0 generations; original provider requests remain untouched.

## Conditions and decision

Both arms use the same frozen integrated package with pending-read and native-write gating. First provider requests are identical. Control restores read after successful table_query. Treatment removes read after a validated host-computed table_query for the rest of that user request. Ordinary prompts, schema/result text and decoding stay identical. No other model instructions or answer data are added. Edits still restore read after success; unsupported fallback keeps standard tools. Production source and automatic profile selection are unchanged.

Official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, seeds 1701 and 1702, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. Three reused synthetic wiki documents and twelve supported request forms; arbitrary natural language and other host compositions remain unmeasured. Final-response checks retain the prior required-literal/zero-match logic and do not grade every prose claim. Final completion additionally requires nonempty assistant text with stop reason stop and no recognized tool-call markup.

Preregistered gate requires 24/24 exact structured queries, no harmful changes, at least 23/24 literal checks and no decrease versus control, at least 11/12 literal checks per seed, all 24 completed text responses, at least 20% lower mean elapsed time, no increase in mean generated tokens, zero successful hidden reads, all 56 CPU preflights, and exact parser agreement. A pass supports production integration and broader retention, not automatic adoption or publication. Historical results remain current within their scopes.

Gate passed: False.

## Evidence

Prefix: bench/results/lfm3_query_final_v1_20261120. Package/provenance, reach analysis, preregistration, all 56 CPU task/condition ceilings, lifecycle and parser preflights, first-request capsules and source/runtime identities were frozen before inference. Retained all scored sessions, requests, raw/wire/slot captures, per-turn documents, host query reports, final text, grading and analysis. Progress JSON is mutable telemetry. Finalization uses saved evidence only.
