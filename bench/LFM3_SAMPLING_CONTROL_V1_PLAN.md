# LFM3 sampling control v1

## Question and scope

Preregistered 2026-11-14 before new sampled outcomes. Tracking issue: https://github.com/pdalinis/incise/issues/61. Does replacing our original decoding parameters with Liquid's currently recommended general/tool-use values improve the same LFM3 wiki-editing tasks? This is a cheap targeted control before considering fine-tuning. Benchmark impact: targeted live remeasurement of decoding across a fixed standard tool composition; no product changes. Archived runs and the unrun original 960-trial campaign remain unchanged.

## Population and pairing

Use the same eight selected tasks as diagnostic v1: add-row-aligned-repad, add-item-paren-delimiter, add-item-mixed-markers, insert-release-at-top, insert-troubleshooting, insert-subsection-last, clear-title, release-bump. Use one fresh paired seed, 303, for 16 live sessions (eight pairs). Alternate condition order by task index so four pairs run original-first and four recommended-first. Run fresh original-setting controls rather than comparing with historical trials. This small, failure-selected pilot does not establish general model accuracy or precise significance.

## Control and treatment

Original: temperature=0.6, top_k=0, repeat_penalty=1.0. Recommended-three-knob treatment: temperature=0.1, top_k=50, repeat_penalty=1.1, as specified by the current LiquidAI/LFM3-1.7B model card. Map the card's repetition_penalty name to llama.cpp's repeat_penalty. Pin repeat_last_n=64 explicitly in both conditions, matching the current server's effective default. Keep top_p=0.95, min_p=0, presence penalty=0 and all other request values unchanged. This isolates the three named settings as a bundle; it does not isolate temperature alone or claim to reproduce unspecified vendor defaults. Archive the model-card revision/hash and quoted sampling line.

## Fixed execution

Retain official LFM3-1.7B Q8_0 revision cd0c74c575b5c416f3011b5b4c298077f26ca8c2, llama.cpp b11960, Pi 1.0.4, Incise binary/package 0.5.0, and loopback port 8082. Keep the standard eight Incise tools plus identical native read/edit/write tools. Keep the frozen user prompts, chat template, fixture directory pathname, schemas and result text. Enable and preserve reasoning, allow eight assistant turns and 8192 completion tokens per request, and cap each session at 1800 seconds. Disable parallel tool calls, cross-request prompt cache, skills, project context, persistence, compaction and agent retries. Preserve four-turn snapshots as secondary diagnostics, not a new budget treatment. Never change the user's separate port-8081 server.

## Parser conformance preflight

Before scored inference, compile a CPU-only probe against the exact b11960 source release, using the live server's chat template, BOS/EOS strings and tool schemas. Format known assistant tool arguments using that template, then parse the emitted call with the same runtime parser. Test empty string, null, boolean, integer, decimal, date string, literal quote characters, marker-prefixed string, and a JSON selector object. Test explicit matching types, the standard frontmatter value schema, and the safe-small unconstrained value schema. Preserve raw serialized calls, parsed values/types, source/template hashes and failures. This tests deterministic formatting/parsing, not model choice or quantization quality. Typed canonical round-trip failures stop scored sampling pending diagnosis; untyped ambiguities are reported and limit interpretation but are not silently repaired. Include a tool-result replay/template check. Do not spend model trials tuning parser inputs toward favorable scores.

Pre-inference CPU finding: typed cases passed 10/10 and safe-small passed 10/10. The canonical standard call placed optional value before required action and was unrecognized in 10/10 cases. An additional CPU-only diagnostic using the same values with all required arguments first passed 10/10 in each mode. The pinned parser source separates required and optional parameters this way. Preserve both diagnostic artifacts and exact probe versions. This ordering limitation is distinct from scalar corruption; we have not established that it caused prior benchmark failures. Keep the runtime and schemas unchanged for both sampling conditions and report the limitation. The typed round-trip gate passes; this finding does not change the predefined task population, decoding comparison, or score rules.

## Preflight and validation

Commit this plan before new scored inference. Verify pinned model/runtime/binary hashes and actual model identity. Require all eight ideal calls to pass through the unchanged standard profile, and confirm schema/prompt metadata against the prior verified profile. Check the two constructed provider requests differ only in temperature, top_k and repeat_penalty; assert actual outgoing payloads use the expected values and fixed repeat_last_n. Compare the first provider system/user prompts and tool definitions within each pair and stop on unexplained changes. Freeze source, task, fixture, parser-probe, schema, prompt, runtime, vendor-source and command hashes in a new manifest. Retain all raw requests, responses and per-turn snapshots using the verified diagnostic instrumentation.

## Outcomes and stopping

Primary endpoint: strict correct final document at eight turns, with unchanged check_result grading. Secondary: the existing preregistered diagnostic intent audit, harmful/destructive changes, argument contamination, refusals, native edit/write bypass, request count, tokens and elapsed time. Report all eight paired outcomes, wins/losses, descriptive exact McNemar, and the selected-task/single-seed limitation. Treat a recommended-setting gain as preliminary only; report regressions and harm equally. No model or profile promotion follows automatically. A lower call/token cost without accuracy gain is still useful evidence.

Finish the fixed 16 sessions without efficacy-based early stopping. Wall timeouts count as incomplete outcomes rather than exclusions; grade changed bytes regardless of execution error. Retry once only for transport failure before a completed model turn. Preserve all attempts. Stop on model/configuration mismatch, confinement failure, broken instrumentation or typed parser failure. No prompt, schema, parser, decoding or grading changes are allowed in response to new outcomes.

## Artifacts

Write new immutable parser preflight, source provenance, manifest, raw sessions, graded checkpoints and final analysis under bench/results/lfm3_sampling_control_v1_20261114. Retain per-request/per-turn traces under condition-specific subprefixes. Maintain an explicitly mutable progress JSON after each completed session, with paired comparisons using only complete pairs. Resume only matching-manifest, source-unchanged records; reject incomplete orphan attempts rather than overwriting their traces. Finalize from saved records without repeating inference. Earlier results stay valid only under their original conditions and are not replaced by this pilot.
