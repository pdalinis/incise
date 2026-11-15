# LFM3 adapter control v2 plan

## Reason for version 2

Benchmark impact: targeted live remeasurement required. Version 1 stopped after six sessions: its capture wrapper awaited the whole response before returning from fetch, triggering the OpenAI client's five-minute fetch timeout during the second request of the third Hermes session. The raw capture is missing for that interrupted request; the unchanged file is not evidence of a model editing error. The first two fully valid pairs were both correct in both conditions. Preserve all version 1 records, traces, manifest and interruption evidence; do not pool them into version 2 or describe the interrupted run as complete.

The local OpenAI client clears its request timer only when its fetch call returns. Version 2 returns the response headers immediately and captures a response clone concurrently. Before the next model request, and before returning the final worker result, it waits for capture to finish. This retains exclusive-slot raw output without extending the fetch promise across generation. Node regression tests verify early headers, next-request barriers, preserved request fields and capture-error handling. The paired-summary labels are also corrected and tested in the new collector. These are instrumentation changes, not changes to model instructions or tools.

## Fixed comparison

Run 16 fresh sessions, eight diagnostic tasks crossed with base and Hermes adapter conditions, using fresh seed 505. Alternate condition order by task index. Do not reuse any version 1 session. The task IDs, standard tool profile, native read/edit/write tools, original sampling parameters, model files, runtime, eight-turn cap, 8192 output tokens per request and 1800-second session wall timeout are the same as version 1.

Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1.0, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false; reasoning enabled and preserved. The only paired first-request input difference is lora [{id:0,scale:0}] for base versus [{id:0,scale:1}] for Hermes. Same official Q8 base, Incise 0.5.0, pinned llama.cpp b11960, 32768 context, dedicated single slot on port 8082. Leave the user's MiniCPM server untouched.

Pin adapter GGUF revision 29624efd1658b637dde624acf717192caca84b56, SHA256 66f03073ac573cb0e2660ccd49e29bd883a54d1657564d172ecc814334708794, and PEFT card revision 9d96757a4d8f94dca024b745014955e1e5a3371b. This evaluates transfer into Pi/Incise, not the authors' Hermes harness results.

## Preflight and gates

Commit this new plan and collector before any version 2 model inference. Verify pinned file hashes, live adapter inventory, unchanged standard schemas and runtime template, eight ideal edits, one exclusive slot and actual per-request seed/adapter scale. Freeze all collector, capture helper, schema, prompt, task and runtime provenance in a new manifest before scoring. Preserve rendered prompts, raw pre-parser generations, wire responses, exact outgoing requests, per-turn snapshots and final documents.

The first scheduled session validates end-to-end raw capture; stop if instrumentation fails. Require successful nonempty raw capture and completed-slot generation for every completed request. Interrupted requests may retain partial wire evidence in separately named capture-error files, but must not silently pass validation. No automatic transport retries. Preserve every attempt; orphan traces refuse overwrite.

Stop on configuration mismatch, worker failure, confinement failure, missing completed-request raw evidence or changed frozen sources. Record session wall timeouts as outcomes. Finish the fixed population without efficacy stopping. Do not modify prompts, tools, schemas, model settings or graders based on outcomes.

## Scoring and decision

Primary endpoint: paired strict correctness at eight turns. Secondary: unchanged supplemental intent audit, harmful/destructive document changes, model requests, generated tokens and elapsed time. Retain four-turn checkpoints. Compare only complete valid pairs in provisional summaries; report execution failures separately from model task errors.

A single seed on eight failure-selected tasks is diagnostic and does not establish overall accuracy or justify automatic adapter promotion. Confirm promising transfer on fresh documents and multiple seeds. Lack of transfer does not rule out Incise-specific training. Old smoke, diagnostic, sampling and interrupted adapter v1 claims remain scoped to their original conditions.

## Artifacts and completion

Use new prefix bench/results/lfm3_adapter_control_v2_20261115. Preserve the manifest, raw sessions, graded checkpoints, final analysis, raw parser replay and both condition trace directories. Progress JSON is explicitly mutable telemetry. The report finalizer uses saved records without inference, checks the paired statistics independently, writes through Incise and preserves original collector analysis. Schedule reporting after successful collection rather than polling a finished process PID.

CPU reconstruction of 253 historical delivered calls remains separate from actual raw replay. No historical raw tokens have been recovered for the interrupted request. Version 2 closes that observation gap prospectively.
