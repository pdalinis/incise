# LFM3 adapter control v1 plan

## Hypothesis and scope

Benchmark impact: targeted live remeasurement required. Test whether the Hermes-trained LoRA improves Incise task performance when transferred into the existing Pi harness. This is not a reproduction of the authors' Hermes/data-analysis evaluation. Production code, published tools, corpus fixtures, graders and historical results remain unchanged.

Offline prerequisite: reconstruct all 253 delivered calls from the 48 earlier diagnostic and sampling sessions through the pinned template/parser. All passed in both observed-key and required-first order; no unparsed call markup was present in saved assistant text. Original pre-parser tokens were not retained, so dropped calls cannot be ruled out. The required-before-optional synthetic limitation remains documented, with no attribution to earlier failures.

## Design

Run 16 fresh sessions: the same eight diagnostic tasks, base and Hermes conditions, seed 404 for each. Alternate condition order by task index. Both use the existing standard eight Incise tools plus native read/edit/write, eight-turn cap, 8192 output tokens per request, 1800-second wall timeout, unchanged prompts, schemas, fixture-copy pathname and reasoning settings. Retain four-turn snapshots as secondary observations.

Hold the original decoding fixed: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1.0, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false, reasoning enabled and preserved.

Use the identical official Q8_0 base, Incise 0.5.0 and pinned llama.cpp b11960. Load one adapter on a dedicated single-slot server on port 8082. Set per-request lora to id 0, scale 0 for base or scale 1 for Hermes; this must be the only difference between paired first provider requests. Resident zero-scale adapter avoids server-restart differences. Do not use the user's MiniCPM server on port 8081.

Pin GGUF revision 29624efd1658b637dde624acf717192caca84b56 and adapter SHA256 66f03073ac573cb0e2660ccd49e29bd883a54d1657564d172ecc814334708794. PEFT card revision 9d96757a4d8f94dca024b745014955e1e5a3371b documents training; the GGUF has not been independently evaluated by its authors.

## Preflight and observation

Commit this plan and collector before model inference. Verify model/runtime/binary/adapter hashes, live adapter inventory, unchanged runtime template and standard tool metadata, all eight ideal calls, one exclusive slot and decoding request construction. Freeze source, tool, task, model, runtime, adapter and command provenance in a new manifest before scoring.

Enable LLAMA_SERVER_SLOTS_DEBUG=1 and --slots for observation only. The worker retains exact outgoing requests and HTTP response streams and reads the completed exclusive slot before returning the response to Pi. This saves the rendered prompt and raw pre-parser generated text, plus effective seed and adapter parameters. Buffering changes delivery timing but not model request content; both conditions use it. Require a nonempty completed raw generation and matching effective adapter scale/seed for each completed request. Record all attempts; orphan trace directories refuse overwrite.

The first scheduled session also verifies raw capture end-to-end. If capture is invalid, stop before interpreting any score; preserve the failed evidence and use a separately named protocol after fixing instrumentation. No scoring-driven prompt/schema/decoding changes.

## Endpoints and stopping

Primary endpoint: paired strict correctness at eight turns. Secondary: unchanged preregistered supplemental intent audit, harmful/destructive document changes, requests, generated tokens and local elapsed time. Quoted-empty-title audit remains separate from historical strict grading.

Finish all 16 sessions without efficacy stopping. Timeouts are outcomes, not exclusions. No automatic transport retry in this pilot; preserve failed attempts and stop on worker failure, configuration mismatch, confinement failure, missing completed-request raw evidence or changed source hashes. Compare complete pairs only in provisional summaries. Do not silently overwrite any attempt or historical result pool.

This single-seed, failure-selected pilot can identify transfer behavior but cannot establish overall accuracy. Do not automatically adopt the adapter. If it improves these tasks, confirm on fresh documents and multiple seeds before recommending it for production. If it fails, that is evidence about this adapter's transfer, not proof that Incise-specific training cannot help.

## Artifacts

Save all evidence under bench/results/lfm3_adapter_control_v1_20261115: immutable manifest, raw sessions, graded checkpoints, final analysis, and separate base/hermes trace directories. Progress JSON is explicitly mutable telemetry. Freeze the source state before scoring; complete report and preservation after collection. Earlier smoke, diagnostic and sampling results retain their original limited claims.

Deterministic reconstruction evidence is separately named bench/results/lfm3_recorded_call_reconstruction_v1_20261115.json and must never be described as replay of original pre-parser tokens.
