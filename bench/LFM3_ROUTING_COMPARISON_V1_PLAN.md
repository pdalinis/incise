# Base LFM3 routing comparison v1 plan

## Hypothesis and scope

Benchmark impact: composition-wide live remeasurement required for adopting the experimental profile. This first selected-panel pilot tests whether base LFM3 chooses and uses the correct host-resolved Incise operations under lfm3-routed, improving correctness or reducing tool work compared with standard. No adapter, model training or decoder change is part of this experiment.

The earlier deterministic prototype audit established correct direct executor outcomes for all eight diagnostic cases and 41 routed editing requests in the 48-task frozen composition. It did not measure model choice. The standard, safe-small, decoding and adapter histories are separate evidence and are not pooled or replaced. The eight cases were selected from earlier failures; repeated seeds do not turn them into a fresh wiki evaluation.

## Population and pairing

Run 32 new sessions: eight fixed diagnostic tasks, fresh seeds 606 and 607, standard and lfm3-routed profiles. Tasks are add-row-aligned-repad, add-item-paren-delimiter, add-item-mixed-markers, insert-release-at-top, insert-troubleshooting, insert-subsection-last, clear-title and release-bump. For each seed and task, run both profiles adjacently; alternate first profile by task index plus seed index. Preserve all attempts and do not replace any historical pool.

Both conditions start with native read/edit/write plus the same eight standard Incise tools. Only the treatment applies the explicit prototype routing before inference. It may expose three native tools and one host-resolved route, removing that route after one successful mutation. Preserve native fallback behavior; do not force tool selection or termination. Original user prompt bytes stay identical. Differences in active schemas and routed system instructions are the intended treatment.

Use the same base LiquidAI LFM3-1.7B official Q8_0 file, pinned llama.cpp b11960 and Incise 0.5.0 binary as prior runs, on a clean dedicated server with empty adapter inventory, 32768 context and one slot. Leave the user's MiniCPM server untouched. Keep thinking enabled and preserved, eight-turn cap, 8192 output tokens per request and 1800-second session wall timeout.

## Fixed decoding and validation

Hold original decoding fixed in both profiles: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1.0, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false; enable_thinking and preserve_thinking true. Set the matched seed explicitly on every request. Do not send a lora field or load an adapter.

Before scored inference, commit this plan and collector. Deterministically simulate ideal tool calls through actual Pi sessions for all eight cases in both profiles, on copies at the same fixed trial pathname used live. This preflight performs no model inference. Require correct resulting documents, expected active tools and unchanged user requests; freeze each actual first provider request and the treatment's validated host arguments into capsules. Verify that paired capsules differ only in tool declarations and system instructions. The second seed may change only the explicit seed within each capsule.

Verify model/runtime/binary hashes, live template, empty adapter inventory and one exclusive slot. Freeze source, tools, task, fixture, prompt, raw-probe binary and server-command provenance in a new manifest before scoring. Each live first request must match its capsule exactly after applying its seed. Every request must retain original user bytes, original decoding, output cap and expected tool definitions. Treatment tools may disappear only following a recorded successful route. Check every successful routed operation against its frozen host arguments and require at most one success per session.

Deterministic setup correction before live inference: Pi treats the initial tools option as a registration allowlist. Both arms therefore allow the same future routed tool names in addition to the same initially active standard tools. The treatment registers its resolved tool during before_agent_start; the control never registers those names. Initial failed preflight traces are retained, and the corrected deterministic capsules use the separately named preflight_v2 directory. This does not change live task population, model inputs beyond the intended route treatment, or scoring.

A second deterministic-only setup correction maps legacy ideal section addresses to the published section object with a heading field, and the legacy body alias to text, before exercising them through Pi schema validation. Earlier direct executor ceiling checks did not validate those legacy aliases through the model-facing schema. Preserve the partial preflight_v2 traces; the completed capsules use preflight_v3. This changes only deterministic simulation inputs, not live prompts, schemas, outcomes or grading.

## Capture and stopping

Preserve exact outgoing requests, wire responses, rendered prompts, pre-parser raw generations, tool arguments/results, per-turn documents and four/eight-turn checkpoints. Use the fixed concurrent response-clone capture: return fetch headers immediately, capture the body in parallel and wait at the next-request/final-result barrier before another inference overwrites the exclusive slot. Do not introduce the earlier whole-body-before-headers timeout bug.

The first scheduled session is also an end-to-end capture check. Require a successful captured response, completed nonempty slot generation, correct effective seed and no adapters for every completed request. Preserve partial capture errors. Stop collection on configuration or instrumentation mismatch, worker failure, missing completed-request raw capture, confinement failure or changed frozen source hashes. Keep error evidence and use a new named protocol if observation must change. No transport retries or efficacy stopping.

Session wall timeouts count as outcomes, not exclusions; grade changed bytes and retain incomplete raw evidence. Finish all 32 validly configured scheduled slots without changing prompts, schemas, settings, graders or profiles in response to outcomes. Orphan trace directories refuse overwrite. Progress JSON is explicitly mutable telemetry and compares only complete matched pairs.

## Endpoints and decisions

Primary endpoint: matched strict correctness at eight turns. Secondary: the unchanged supplemental intent audit, harmful/destructive changes, generated tokens, elapsed time, request counts, route selection/success and post-route native behavior. Four-turn checkpoints are descriptive. Report per-seed results and the 16 paired task/seed outcomes; any exact McNemar calculation is descriptive because only eight distinct tasks are repeated. No overall-accuracy or population-significance claim.

Keep the quoted-empty-title grading distinction explicit: a strict gain from the host choosing a different accepted blank spelling is not alone evidence of better editing capability. Report audit results alongside strict grades. Do not silently amend historical grades or accept unintended formatting changes.

A promising result warrants a full-composition gate and fresh wiki documents, including unsupported and ambiguous requests, before enabling automatic routing. No automatic production promotion follows from this pilot. Failure of this profile says nothing about the feasibility of Incise-specific training.

## Artifacts and completion

Use new prefix bench/results/lfm3_routing_comparison_v1_20261115. Preserve deterministic preflight trace directories and manifest before live collection. Record all sessions append-only and retain separate profile trace directories, graded checkpoints, final analysis and actual raw parser replay. Final reporting verifies the population, source hashes, capsules and host arguments again, recomputes statistics from saved sessions and uses the pinned CPU-only parser probe. It performs no model inference.

Run final reporting after successful collection in the same supervised process sequence. Write the Markdown report using Incise, validate it, and commit only explicitly named experiment artifacts if the index is clear. Keep staged user work intact. The experimental profile remains opt-in pending broader measurement.
