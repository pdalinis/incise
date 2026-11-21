# Base LFM3 filtered-query execution receipt v1 report

## Results

All 24 scheduled sessions retained: six selected reads at two fresh paired seeds. Three tasks had reread residue; three clean tasks are controls. This is a selected-case experiment and does not replace the failed broader retention gate.

| Measure | Guided result | Query receipt |
| --- | --- | --- |
| Exact structured query correct | 12/12 | 12/12 |
| Harmful changes | 0/12 | 0/12 |
| Mean seconds | 86.65 | 49.07 |
| Mean generated tokens | 1310.33 | 764.67 |
| Mean requests | 2.25 | 2.17 |

Final-response literal checks: {"guided-result": {"n": 12, "passed": 12}, "query-receipt": {"n": 12, "passed": 12}}.

Completed text responses: {"guided-result": {"n": 12, "passed": 12}, "query-receipt": {"n": 12, "passed": 12}}.

- fresh-read-components, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-components, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-compound, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-compound, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-no-match, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-no-match, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 2001, query-receipt: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 2001, guided-result: correct; answer check True; final completion True.
- fresh-read-components, seed 2002, query-receipt: correct; answer check True; final completion True.
- fresh-read-components, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-compound, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-compound, seed 2002, query-receipt: correct; answer check True; final completion True.
- fresh-read-no-match, seed 2002, query-receipt: correct; answer check True; final completion True.
- fresh-read-no-match, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 2002, query-receipt: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 2002, query-receipt: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 2002, guided-result: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 2002, query-receipt: correct; answer check True; final completion True.

## Mechanism and validity

Post-query read attempts/executions: {"guided-result": {"post_route_read_attempts": 3, "pre_route_read_attempts": 0, "successful_post_route_reads": 2, "successful_pre_route_reads": 0}, "query-receipt": {"post_route_read_attempts": 2, "pre_route_read_attempts": 0, "successful_post_route_reads": 2, "successful_pre_route_reads": 0}}. Raw read remains available after success in both arms.

Residual/clean groups: {"clean-controls": {"guided-result": {"answers": 6, "completion_tokens": 503.1666666666667, "correct": 6, "elapsed_s": 38.75166666666667, "n": 6}, "query-receipt": {"answers": 6, "completion_tokens": 470.0, "correct": 6, "elapsed_s": 36.45, "n": 6}}, "residual": {"guided-result": {"answers": 6, "completion_tokens": 2117.5, "correct": 6, "elapsed_s": 134.54833333333332, "n": 6}, "query-receipt": {"answers": 6, "completion_tokens": 1059.3333333333333, "correct": 6, "elapsed_s": 61.699999999999996, "n": 6}}}.

Residual latency by seed: {"2001": {"guided-result": {"elapsed_s": 132.60999999999999, "n": 3}, "query-receipt": {"elapsed_s": 48.22666666666667, "n": 3}}, "2002": {"guided-result": {"elapsed_s": 136.48666666666665, "n": 3}, "query-receipt": {"elapsed_s": 75.17333333333333, "n": 3}}}.

Answer checks by seed: {"2001": {"guided-result": {"n": 6, "passed": 6}, "query-receipt": {"n": 6, "passed": 6}}, "2002": {"guided-result": {"n": 6, "passed": 6}, "query-receipt": {"n": 6, "passed": 6}}}.

Paired exact-query outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 12, "right_only_correct": 0}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 12, "right_only_correct": 0}}. Values are descriptive on selected tasks, reused documents and repeated seeds.

Parser replay: 53/53 generations match delivered calls; 0 errors. Original requests were replayed without tools normalization.

## Conditions and decision

Both arms load the same frozen packaged completion-guidance integration. Treatment prefixes only successful validated filtered-query text with Executed query: followed by JSON.stringify(details.query), then two newlines and the untouched original result. The prefix persists when the tool declaration disappears. Unfiltered results, exact report/query metadata, the original generic note, tool menus, refusal/confinement text and user/system messages remain unchanged. No source-path hint or answer key is added. Production code and automatic profile selection are unchanged by this experiment.

Residual tasks: fresh-read-compound, fresh-read-no-match, fresh-read-quoted-or. Clean controls: fresh-read-components, fresh-read-quoted-and, fresh-read-owner-version. Seeds 2001 and 2002; official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. Final-response checks remain required-literal/zero-match checks, not full semantic grading. Completion additionally requires nonempty assistant text with stop reason stop and no recognized tool markup.

Gate: treatment 12/12 exact query results and final-response checks, all 12 completed text responses, zero harm, all six answers per seed, at least 20% lower selected-panel and residual-group mean elapsed time, no higher overall generated tokens, clean-control mean elapsed time no more than 110% of control, no residual-group latency regression at either seed, no successful hidden pre-route reads, all 56 CPU ceilings and six lifecycle cases valid, and exact parser agreement. Passing supports the receipt hypothesis on this selected panel and a later family-wide check; it does not adopt or publish it. Earlier pools and the failed broader guidance retention gate remain current in their scopes.

Gate passed: True.

## Evidence

Prefix: bench/results/lfm3_query_receipt_v1_20261121. Reach analysis, preregistration, identical package provenance, 56 actual-SDK deterministic ceilings, six multi-user lifecycle cases, pinned parser preflight, CPU/final manifests and source/runtime identities precede inference. Deterministic inputs differ only by the filtered-query prefix; unfiltered/edit/fallback paths retain identical provider requests. All live sessions, exact requests/results, raw/wire/slot captures, per-turn documents, final text, grading and analysis are preserved. Progress is mutable telemetry. Finalization uses saved records only.
