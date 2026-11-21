# LFM3 within-session prompt cache control v1

## Question and motivation

The closed private focus v1 partial run contains a fixed-deadline outcome, not an accuracy or speed pass. Completed generations in that timed-out session spent about 432 seconds processing prompts and 140 seconds decoding, with zero cached tokens. Its preregistered settings set cache_prompt=false on every request. Test whether the dedicated runtime can reuse unchanged context within a session before changing structural tools or interpreting this overhead as intrinsic model tool-call failure. No new cache-control inference has occurred when this plan is written.

## Frozen public contexts and comparison

Use the first four ordered actual provider requests from public-019/focus in the completed public workflow setup v2 CPU ceiling. These are synthetic public contexts, with teacher-supplied prior messages/results, taken before any task mutation. They do not contain private wiki documents. Preserve all message, tool, thinking, model and sampling bytes. Set seed=2303, max_tokens=128 and stream=false for every request, and remove the streaming-only stream_options field. The small output cap bounds cost; this is a prompt-processing diagnostic, not a task-completion measurement. Do not execute generated calls.

Collect eight requests in fixed order: four contexts with cache_prompt=false, then the same four contexts with cache_prompt=false for the first and true for the remaining three. Starting both episodes uncached prevents a cross-condition context warm start. Record the single fixed block order as a limitation: no broad latency or causal accuracy claim follows from this small timing check. No old completed trial is replaced, retried, or pooled into this control.

## Runtime identity and preflight

Use the existing adapter-free LFM3-1.7B Q8_0 file and pinned llama.cpp b11960 server on loopback 8082 with the same reasoning, context, one slot and decoding settings. Freeze actual checkpoint bytes, server properties, source/provider request identities, plan and control script. Commit the plan, script and public manifest commitment before inference. Keep the user’s other server on 8081 untouched. Require the completed forty-session public scripted ceiling and its 360-generation native parser preflight. Payload tests must establish that the two conditions differ only in the cache flag after their first request and that prompt/tools/thinking remain unchanged. No external network access, arbitrary executor or model-selected tool action is part of this control.

## Endpoints and decision

Primary endpoints are prompt_n, cache_n and prompt_ms for each context and condition. Record predicted_n, predicted_ms, full elapsed time, usage and finish reason as diagnostics. A 128-token length finish is an expected bounded diagnostic outcome, never evidence of a correct answer. Preserve all raw response JSON and completed debug slots.

Reuse works if both first contexts report zero cached tokens, at least two of the three later cached-condition contexts report positive cache_n, and summed later prompt_ms is lower with caching. Otherwise investigate the runtime without changing the task population or claiming a benefit. If this diagnostic passes, a separately preregistered whole-workflow campaign must test first-request-cold/within-session-cache behavior in both arms with original answer budgets and full grading. This control cannot approve LFM3 support or supersede any earlier accuracy score.

## Stopping and artifacts

Collect all eight requests without efficacy peeking. Stop and preserve on source/request/model/runtime drift, occupied exclusive slot, network/HTTP error, missing response/timing capture or a request exceeding 120 seconds. Do not retry inference. After each completed response allow at most ten seconds of read-only slot polling to distinguish cleanup from a lost slot; stop if it remains busy. Never overwrite an existing live directory.

Use new work prefix /private/tmp/incise-lfm3-cache-control-v1-20261121 and public artifact prefix bench/results/lfm3_cache_control_v1_20261121. Public artifacts may include these public contexts and generic timing aggregates. No private wiki text, identity, prompt, answer or trace belongs in this pool. Benchmark impact classification: targeted live runtime remeasurement; no production integration or existing prompt/schema modification.
