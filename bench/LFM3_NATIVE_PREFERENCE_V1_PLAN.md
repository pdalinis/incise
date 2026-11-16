# Base LFM3 native write preference v1 plan

## Hypothesis and scope

Benchmark impact: targeted live exposure experiment across the existing eight-task diagnostic panel; full-composition and fresh-document validation remain required for adoption. The prior 32-session comparison recorded only three successful resolved-tool uses across 16 routed sessions. Test whether native edit/write availability draws base LFM3 away from the available host-resolved operation.

Both arms use the same experimental lfm3-routed profile. Control routed-native retains read/edit/write. Treatment routed-no-native-writes removes edit/write after a validated route is activated, retaining read and the resolved operation. After route success, treatment keeps read while control retains its three native tools. No added instruction, forced tool choice or forced termination is part of the treatment. The only paired first-request difference must be tool declarations.

Use a benchmark-only wrapper. Do not change production profiles, the CLI, standard schemas, graders or automatic profile selection. Unsupported requests retain the normal fallback, including native writes; restore previously hidden native tools before a new user request is routed. Keep all historical pools and claims scoped to their original conditions.

## Population and fixed settings

Run 32 fresh sessions: the same eight diagnostic cases crossed with seeds 708 and 709 and both exposure conditions. Tasks are add-row-aligned-repad, add-item-paren-delimiter, add-item-mixed-markers, insert-release-at-top, insert-troubleshooting, insert-subsection-last, clear-title and release-bump. Run conditions adjacently for each task/seed; alternate their order by task index plus seed index. Do not reuse prior control sessions.

Use the unchanged base LiquidAI LFM3-1.7B official Q8_0 checkpoint, pinned llama.cpp b11960, Incise 0.5.0, 32768 context, one exclusive slot on the dedicated port 8082 and no adapters. Leave the MiniCPM server untouched. Keep reasoning enabled and preserved, an eight-turn cap, 8192 output tokens per request and a 1800-second session wall timeout.

Hold original decoding fixed: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1.0, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false, enable_thinking and preserve_thinking true. Both sessions begin with the same SDK allowlist, including the same future route names; active exposure changes only after route resolution. Preserve the original user prompt, system instructions, target definition and host-resolved arguments in both arms.

## Deterministic preflight and capture

Commit the plan and collector before scored inference. Through real Pi sessions with simulated provider calls, execute the correct host route for all eight tasks in both conditions. Require correct documents, identical host arguments, expected dynamic tool surfaces and paired first requests identical after removing only tools. Freeze actual first requests, schema definitions, rendered system/user content and host argument capsules in a new manifest.

In each gated deterministic session, deliberately request native edit and write before the resolved operation. Require both to return tool-not-found errors without changing the fixture, then require the hash-guarded route to succeed. Separately exercise an unsupported framed request in each condition: require the standard fallback surface and a successful idempotent native write on a copied fixture. Unit tests cover retaining read, keeping writes hidden after success, restoring only previously hidden tools at the next request, and leaving the control unchanged. These preflight probes perform no model inference.

Verify model/runtime/binary hashes, empty adapter inventory, identical live template, one exclusive slot and the pinned CPU parser probe. Freeze all source, task, fixture, prompt, schema, server-command and binary hashes before scoring. Every live first request must match its capsule with its scheduled seed; later definitions and decoding remain checked. Every successful host route must match its capsule arguments and may succeed once at most.

Reuse the validated concurrent raw capture, returning fetch headers immediately and waiting for clone capture before the next inference or final result. Retain exact outgoing requests, wire responses, pre-parser output, rendered prompts, tool attempts/results, per-turn documents and four/eight-turn checkpoints. Effective seed and empty adapter parameters must match for every completed response.

## Endpoints and stopping

Primary endpoint: paired strict correctness at eight turns. Report the unchanged supplemental intent audit alongside it, with quoted-empty-title alternatives kept separate. Secondary endpoints are routed call attempts, validated routed successes, native write attempts and successes, post-route native write attempts, read attempts, harmful/destructive document changes, requests, generated tokens and elapsed time. Report per-seed results. Only eight distinct tasks are repeated; 16 pairs are not 16 independent task families, and any exact McNemar values are descriptive.

An attempt to call an unavailable edit/write tool is model behavior and is not itself an instrumentation error. Any successful execution of a hidden native write is a gate failure and stops collection. Also stop on configuration mismatch, worker failure, missing completed-request raw capture, off-target writes, changed source hashes or host-route argument drift. Preserve partial evidence. Do not alter observation or model-facing behavior in response to live scores; use a new named protocol if a correction is required.

No efficacy stopping or automatic transport retries. Session wall timeouts count as outcomes; grade changed bytes and retain partial raw evidence. Finish all 32 validly configured slots. Compare only complete matched pairs in mutable telemetry. Orphan trace directories refuse overwrite. Earlier runs are not pooled, overwritten or silently regraded.

## Artifacts and interpretation

Use new prefix bench/results/lfm3_native_preference_v1_20261116. Preserve deterministic route and fallback traces and freeze the manifest before live inference. Append every live session and retain separate condition traces, graded checkpoints, final analysis, actual raw parser replay and the report. Progress JSON is explicitly mutable telemetry. Final reporting checks source hashes, capsules, population and tool-choice counts independently and performs no inference.

Run reporting only after successful collection in a supervised sequential job. Write and validate Markdown with Incise. Commit only explicitly named owned artifacts when the index is clear. Preserve staged user work.

Higher route use alone is not enough for adoption: assess final documents, damage, failures and latency. The panel is deliberately selected from earlier failures and contains template-recognized requests. A promising outcome warrants full-composition and fresh wiki evaluation, including unsupported and ambiguous requests, before changing default tool availability. This experiment does not test training, a new model or an adapter.
