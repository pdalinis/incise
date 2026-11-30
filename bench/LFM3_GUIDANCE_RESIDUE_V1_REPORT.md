# Base LFM3 guidance residue v1 trace analysis

## Observed cost

The completed retention pool remains unchanged and its overall gate remains failed. This analysis consumes the 48 supported read traces only and neither resamples nor regrades outcomes. Of 24 guided read trials, 4 attempt another read, totaling 5 attempts and 2 confinement errors. Those trials consume 57.5% of guided read time. Across all guided trials, 80.3% of elapsed time follows the first successful exact query. This includes later model generation and any later tool execution; it is not a measurement of raw-read I/O alone.

- fresh-read-compound, seed 1901: 368.77 seconds; 2 extra reads; 2 errors.
- fresh-read-no-match, seed 1901: 179.96 seconds; 1 extra reads; 0 errors.
- fresh-read-quoted-or, seed 1901: 293.11 seconds; 1 extra reads; 0 errors.
- fresh-read-compound, seed 1902: 241.31 seconds; 1 extra reads; 0 errors.

Reaching the frozen 20% latency threshold would require another 62.95 seconds saved across all 24 guided read trials. This descriptive gap does not justify excluding slow trials or changing the gate.

## Interface evidence and limits

After successful queries, all 24 guided follow-up requests expose only read. The table_query declaration containing the host-resolved table/filter disappears. Its exact canonical query is absent from 16 follow-up message histories, and the result contains only table cells/counts plus the generic note. That note points to the query in the tool description even though the description is no longer in the menu. Trusted structured query metadata still exists in host-side details.query, which is not included in the model-visible text.

This is loss of an explicit execution receipt, not proof that the model has forgotten every filter. The original user request and prior model reasoning remain available; earlier reasoning sometimes guesses or restates a filter. The reread traces question whether the zero-argument call applied the right filter, whether two matches can answer singular wording, and whether quoted OR is literal. A persistent executed-query receipt is therefore a testable interface hypothesis.

Both failed reads in the compound seed-1901 trial point at the repository source instead of the copied fixture and receive the unchanged benchmark confinement refusal. The model then treats that error as possible file text. These failures can inflate benchmark latency and are not Incise query-executor defects. Do not weaken confinement, alter those refusal messages or relabel these trials.

## Next bounded experiment

Keep the current experimental implementation and exact generic note unchanged. Test a benchmark-only prefix containing the already executed details.query, without exposing raw documents, adding answer keys, removing read, changing tool schemas, changing the user request or modifying confinement. A small paired population should include the three residual task IDs plus clean controls before another broad retention run. Fresh seeds, fixed endpoints/stops and a committed preregistration are required before inference. The snapshot alone does not establish that a receipt will reduce latency or improve answers.

## Evidence

Prefix: bench/results/lfm3_guidance_residue_v1_20261121. Analysis JSON includes all 48 read summaries, original trace paths, executed queries, exact reports, follow-up menus, timings, reasoning excerpts for extra reads and SHA-256 identities for every consumed pool/request/turn file. The final packaged-retention report and all historical pools remain current in their recorded scopes. No production code, sampling, task bytes or grading changed in this analysis.
