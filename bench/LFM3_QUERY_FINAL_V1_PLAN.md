# Base LFM3 post-query closure v1 preregistration

## Question and reach

The completed pending-read integration achieves 48/48 exact supported tasks in its retention pool but restores raw read after success. Among its 24 treatment table-read trials, ten attempt another raw read after a successful query: eighteen attempts, eleven successful reads and seven errors. One zero-match trial repeats a wrong-path read seven times and delivers no final answer. Prior final-response literal checks are 22/24 and do not certify all prose. Reach evidence is retained under this new prefix, derived only from historical traces.

Hypothesis: after the host returns the complete validated exact table query report, closing raw read for the remainder of that user request reduces repeated reading and latency while retaining or improving final answers. Benchmark impact: family-wide live measurement, with composition-wide consideration because tool availability changes. This is a benchmark-only candidate; production, automatic profile selection and historical pools remain unchanged.

## Population and paired intervention

Run 48 fresh sessions: the twelve supported table-read tasks from bench/lfm3_fresh_tasks_v1.json, two conditions, seeds 1701 and 1702. Use the same three frozen synthetic wiki documents and ordinary In `file.md`, instruction prompts and expected data. Pair sessions adjacently, alternating condition order by task index plus seed index. No historical controls.

Both arms load the exact final npm archive from the completed pending-read production integration and the same bench/lfm3_query_final.ts wrapper. Control read-restored disables closure; query-final enables it. Both initially hide read/edit/write on validated routes. Only after a successful validated host-computed table_query does treatment remove raw read for the rest of that request. In this measured host that leaves no active tools, so the following provider request permits a text answer. Preserve foreign tools, edit verification reads, refusal behavior and standard fallback; restore previously hidden read on the next user request. First provider requests, model-visible instructions, schemas and host result text must match across arms. Do not tune prompts, parsers, results, decoding or answer checks.

## Runtime and budget

Official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, one exclusive slot on port 8082, 32768 context, reasoning enabled/preserved, eight turns, 8192 output tokens per request, 1800 seconds per session. Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false. Pi may omit parallel_tool_calls when it omits an empty tools array; record the exact payload. Do not change or stop MiniCPM on 8081. Fixed copied-fixture cwd /private/tmp/incise-lfm3-query-final-20261120/trial. No retries, tuning, efficacy stops or replacement seeds; timeouts remain outcomes.

## Preflight and validity

Commit this plan, wrapper, runner, finalizer, tests, unchanged package identity and reach evidence before live inference. Require 56 actual-SDK deterministic sessions over all 24 supported tasks plus four unsupported reads in both conditions. Reject native edit/write and pending read on bound routes; execute the bound semantic operation exactly once. Post-query raw read must succeed only in control, while edit-route verification read succeeds in both. Unsupported requests retain successful raw read and unchanged source; supported unbound edits reach exact goldens. First provider requests match for every pair, and all edit/fallback provider requests match. Test next-request restoration, stale-source refusal and stale completion lifecycle before live inference.

Freeze source/task/fixture/package/runtime/CLI/parser hashes, server command/properties, first requests, schemas, resolved arguments, host reports and exact success text. Clone second-seed capsules only by changing seed. Later tool availability must follow a successful frozen operation result, with original read definition pinned from the SDK preflight. Native writers and pre-route reads must not execute on bound routes; post-query reads must not execute in treatment. Refused attempts remain model outcomes. Stop and preserve partial records on configuration/source/schema/runtime/capture/provenance/confinement/worker failure or off-target changes. Never overwrite traces.

Preflight the pinned raw parser with no tools. The existing C++ probe requires payload.tools; normalize a missing field to [] only in parser input, retain the original provider payload and record normalized case IDs. This does not change served requests, model execution or the parser binary.

## Endpoints and decision

Primary endpoints are exact structured query data and mean elapsed time over 24 task/seed observations per arm. Score literal/zero-match final-response checks with the unchanged prior checker, plus separate completed-text checks requiring last message assistant, stop reason stop, nonempty text and no recognized tool-call markup (<tool_call>, </tool_call>, [TOOL_REQUEST]). These checks do not grade every prose claim. Report by task and seed, source preservation, route use, pre/post-query read attempts/executions, final completion, requests, generated tokens, parser agreement and matched outcomes. Monetary costs are unmeasured. Reused documents and repeated seeds limit statistical interpretation.

Pass requires treatment 24/24 exact structured queries and zero harmful changes; at least 23/24 literal checks, no fewer than control, and at least 11/12 at each seed; 24/24 completed text responses; mean elapsed time at most 80% of control; mean generated tokens no higher than control; zero successful hidden reads; all 56 deterministic ceilings and lifecycle/parser preflights valid; all captured raw generations replay with exactly the delivered calls and no parser errors. Pooling cannot conceal a failed seed. A pass supports production integration and broader retention checks, not automatic selection or release publication. Failure requires preserved-trace diagnosis before another named experiment.

## Artifacts and preservation

Use new prefix bench/results/lfm3_query_final_v1_20261120. Retain package provenance, historical reach analysis, discovery, deterministic task/condition and lifecycle traces, parser preflight, manifest, append-only live sessions, raw/wire/slot captures, exact requests, per-turn documents, tool results, final text, grading, analysis, parser replay and an Incise-checked report. Progress JSON is mutable telemetry. A supervised background driver performs saved-record finalization and explicitly stages owned outputs for a local commit only when the index is clear. Historical claims remain valid in their recorded scopes; this candidate is unverified until the run completes.
