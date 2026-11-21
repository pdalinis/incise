# Base LFM3 query completion guidance v1 report

## Results

All 48 scheduled live sessions retained: twelve supported table reads at two paired fresh seeds.

| Measure | Plain result | Completion guidance |
| --- | --- | --- |
| Exact structured query correct | 24/24 | 24/24 |
| Harmful changes | 0/24 | 0/24 |
| Mean seconds | 95.51 | 68.63 |
| Mean generated tokens | 1341.71 | 949.92 |
| Mean requests | 2.62 | 2.21 |

Final-response literal checks: {"completion-guidance": {"n": 24, "passed": 24}, "plain-result": {"n": 24, "passed": 22}}.

Completed text responses: {"completion-guidance": {"n": 24, "passed": 24}, "plain-result": {"n": 24, "passed": 24}}.

- fresh-read-components, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-components, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-compound, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-compound, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1801, plain-result: correct; answer check False; final completion True.
- fresh-read-escaped-pipe, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1801, completion-guidance: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1801, plain-result: correct; answer check True; final completion True.
- fresh-read-components, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-components, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-compound, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-compound, seed 1802, plain-result: correct; answer check False; final completion True.
- fresh-read-no-match, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1802, completion-guidance: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1802, plain-result: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1802, completion-guidance: correct; answer check True; final completion True.

## Mechanism and validity

Read attempts/executions: {"completion-guidance": {"post_route_read_attempts": 5, "pre_route_read_attempts": 0, "successful_post_route_reads": 5, "successful_pre_route_reads": 0}, "plain-result": {"post_route_read_attempts": 15, "pre_route_read_attempts": 0, "successful_post_route_reads": 10, "successful_pre_route_reads": 0}}. Raw read remains available after successful queries in both arms.

By-seed answer checks: {"1801": {"completion-guidance": {"n": 12, "passed": 12}, "plain-result": {"n": 12, "passed": 11}}, "1802": {"completion-guidance": {"n": 12, "passed": 12}, "plain-result": {"n": 12, "passed": 11}}}.

By-seed exact query results: {"audit": {"1801": {"completion-guidance": {"correct": 12, "n": 12}, "plain-result": {"correct": 12, "n": 12}}, "1802": {"completion-guidance": {"correct": 12, "n": 12}, "plain-result": {"correct": 12, "n": 12}}}, "strict": {"1801": {"completion-guidance": {"correct": 12, "n": 12}, "plain-result": {"correct": 12, "n": 12}}, "1802": {"completion-guidance": {"correct": 12, "n": 12}, "plain-result": {"correct": 12, "n": 12}}}}.

Paired exact-query outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 0}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 24, "right_only_correct": 0}}. Repeated seeds and reused synthetic documents limit generalization; statistical values are descriptive.

Parser replay: 116/116 generations match delivered calls; 0 errors. Original provider payloads were replayed without tools normalization.

## Conditions and decision

Both arms use the same frozen integrated package with pending-read and native-write gating. First provider requests and every tool menu match. Both restore read after successful table_query. Treatment appends one generic completion note only to successful validated host-computed table_query text. Exact JSON prefix, report/query details, source hashes and resolved arguments stay unchanged. Edits, refusals and unsupported fallback receive no note. Production source and automatic profile selection are unchanged.

Exact note: Query complete. The JSON above contains every matching row for the host-resolved query in the tool description, in source order. matched counts these returned rows; total counts all source data rows before filtering. Zero or multiple matches are valid complete results. Answer the user's question from these rows now: if matched is zero, say there are no matches; otherwise include all matches. Preserve raw cell text and counts. No further file read or query is needed for this request.

Official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, seeds 1801 and 1802, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. Three reused synthetic wiki documents and twelve supported request forms; arbitrary natural language and other host compositions remain unmeasured. Final-response checks retain the prior required-literal/zero-match logic and do not grade every prose claim. Final completion additionally requires nonempty assistant text with stop reason stop and no recognized tool-call markup.

Preregistered gate requires 24/24 exact structured queries, no harmful changes, at least 23/24 literal checks and no decrease versus control, at least 11/12 literal checks per seed, all 24 completed text responses, at least 20% lower mean elapsed time, no increase in mean generated tokens, zero successful hidden pre-route reads, all 56 CPU preflights and six lifecycle checks, and exact parser agreement. A pass supports integration and broader retention, not automatic adoption or publication. The previous query-closure failure and other historical results remain current within their scopes.

Gate passed: True.

## Evidence

Prefix: bench/results/lfm3_query_guidance_v1_20261120. Package/provenance, historical reach analysis, preregistration, all 56 CPU task/condition ceilings, lifecycle/parser preflights, first-request capsules and source/runtime identities were frozen before inference. In deterministic query pairs the completion note is the sole provider difference; edit and fallback provider requests are identical. Retained all scored sessions, requests, raw/wire/slot captures, per-turn documents, exact host reports, final text, grading and analysis. Progress JSON is mutable telemetry. Finalization uses saved evidence only.
