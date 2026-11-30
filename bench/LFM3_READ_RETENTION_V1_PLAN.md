# Base LFM3 broader pending-read retention v1 preregistration

## Question and existing evidence

The selected nine-task pending-read experiment completed at 18/18 exact structured-task correctness versus 9/18 with read available. Structured read use was 14/14 versus 5/14, with no harmful changes. Both arms passed 13/14 limited final-response checks. Mean elapsed time increased from about 85 to 130 seconds and post-route reading remained possible. This is evidence about route uptake on selected failures, not an improvement in every final answer or cost.

The current question is whether the exact same benchmark-only gate retains correctness across all supported wiki operation families and preserves unsupported fallback at fresh seeds. Do not tune the gate, prompts, package, query parser, executor, decoding or response checks. Production source, automatic profile selection and all historical pools remain unchanged during this run.

Benchmark impact: composition-wide retention consideration across the bounded ordinary-prompt wiki panel. The targeted result remains current within its selected-task scope; this new pool must not silently replace it or carry its rate into broader tasks.

## Fixed population and paired control

Run 112 new sessions: all 28 tasks from the packaged ordinary-prompt panel in both conditions at fresh seeds 1601 and 1602. The supported population contains three table edits, three list edits, three section edits, three frontmatter edits and twelve table reads. Four additional unsupported reads cover OR alternatives, an extra owner condition, contradictory predicates and an extra first-match sentence. Score unsupported routing/source preservation separately from supported task correctness. Ordinary user prompts remain In `file.md`, instruction, using the existing three synthetic documents and frozen goldens/expected queries.

Both arms load the exact same frozen integrated npm package as the targeted read-gate run. Both use the unchanged bench/lfm3_read_gate.ts wrapper; only its pending-read exposure flag differs. Control keeps read available. Treatment hides read only for a validated bound route, restores it immediately after success, and restores only a read that was previously present. Existing native edit/write gating remains in both conditions. Unsupported requests and supported edits that cannot bind a host route keep the same standard tools in both arms. Other foreign host tools remain outside this measured read/edit/write plus Incise composition.

Pair sessions adjacently and alternate package-condition order by task index plus seed index. For bound routes, first requests may differ only by read in the tool declarations. All fallback first requests must be byte-identical. No historical controls are reused. The same package archive, extracted files, prompts, schemas, instructions and results are frozen; there is no new release or adapter.

## Runtime and budget

Use the official base LFM3-1.7B Q8_0 checkpoint, pinned llama.cpp b11960, no adapters, one exclusive slot on port 8082, 32768 context, reasoning enabled/preserved, eight turns, 8192 output tokens per request and 1800 seconds per session. Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false. Leave MiniCPM on port 8081 untouched. Use /private/tmp/incise-lfm3-read-retention-20261119/trial as a fixed copied-fixture cwd. Exact elapsed time and generated tokens are outcomes, not a promised efficiency gain.

## Preflight and validity

Commit this plan, collector, finalizer, tests and unchanged package identity before model inference. Discover all package routes for the full task set without inference. Require 56 actual-Pi ideal-call ceilings at the first seed, one per task and condition. Bound-route preflights must reject valid native edit/write calls in both arms, reject valid pre-route read in treatment, execute the semantic route exactly once, and successfully read after success. Unsupported read preflights must invoke raw read successfully and preserve bytes; their provider requests must match across arms. Supported unbound edits must reach the same exact goldens through standard tools.

Freeze package archive/extracted file hashes, all source/task/fixture hashes, model/runtime/CLI/parser identities, original user messages, first provider requests, schemas, host arguments/reports and server command/properties. Clone the first-seed capsules only by replacing the assigned seed for second-seed requests. Enforce original decoding and unchanged later tool definitions, including restored read pinned to the matched control schema. Host results must match their frozen provenance, with at most one successful bound operation.

A raw read successfully executed before route success is a failure only when treatment has an actual bound route. Native writes are forbidden for bound routes in both arms; they remain valid standard tools for unbound edits. Report routed and fallback read counts separately. Off-target changes, unexpected source/schema/capture/runtime/worker/provenance changes or execution of hidden tools stop collection and preserve partial evidence. Unavailable attempts remain model outcomes. No efficacy stops, transport retries, tuning or mid-run changes; timeouts remain outcomes and orphan traces refuse overwrite. Check module-import isolation and per-seed promotion thresholds before collecting data.

## Endpoints and decision

Primary endpoint covers 48 supported task/seed observations per arm: exact whole-document edit goldens and exact structured query results. A read must actually invoke the structured query to receive this credit. Final-response required-literal/zero-match checks are separate and do not certify every prose statement. Unsupported fallback prose is ungraded. Report family and seed results, paired outcomes, harmful changes, bound-route use, pre/post-success raw read attempts/executions, fallback source acquisition/preservation, requests, generated tokens, elapsed time and parser agreement. McNemar values are descriptive on reused synthetic documents and repeated seeds. Monetary costs are not measured.

Require the treatment to reach at least 22/24 supported correct, at least 11/12 structured reads correct and at least 10/12 mechanical final-response checks in each seed. Also require zero harmful changes across all 56 treatment requests, no pooled correctness regression in any supported family, all eight live unsupported trials declining host routing with unchanged source, zero successfully executed hidden pre-route reads on treatment routes, and valid deterministic preflights. Pooling the seeds must not mask a failed individual seed.

A pass supports integrating this gate into the explicit experimental LFM3 profile after deterministic equivalence checks against the measured wrapper. It does not enable automatic LFM3 selection, certify arbitrary natural-language prompts or other host tool sets, demonstrate better final prose or lower latency by itself, or publish a release. A failure requires diagnosing preserved traces before another named experiment. The prior packaged integration’s failed gate remains current for its recorded condition.

## Artifacts and preservation

Use new prefix bench/results/lfm3_read_retention_v1_20261119. Retain the identical package archive/provenance, full discovery, 56 deterministic task/condition traces and manifest before inference. Store append-only live sessions, condition-specific raw traces, per-turn documents, four/eight-turn checkpoints, exact requests/results, grading, final-text checks, analysis, parser replay and a checked report. Progress JSON is mutable telemetry. A supervised driver runs saved-record finalization and locally commits explicitly named owned outputs only when the index is clear. Use Incise for Markdown structure and checking. Never overwrite earlier artifacts or reformat frozen fixtures.
