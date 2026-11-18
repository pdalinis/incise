# Base LFM3 packaged ordinary-prompt v1 preregistration

## Change and evidence boundary

The previous benchmark-only candidates passed frozen48 at 45/48 and a separate synthetic wiki panel at 24/24, with no harmful changes. Their exact scopes and historical pools remain unchanged. This step integrates the behavior into the explicit INCISE_PROFILE=lfm3-routed Pi extension: native edit/write gating for validated routes, complete read-request parsing, exact structured results through table_query, source-change checks, and one successful execution per request. Auto still treats LFM3 as unknown and selects standard. Other profiles retain their default behavior.

Benchmark impact: composition-wide consideration for the explicit LFM3 integration, measured here on all five families in a bounded 24-task retention panel plus four unsupported reads. Package tool names, result framing and ordinary prompt framing differ from the prototype, so prototype rates are not carried forward. This run does not refresh the full historical 48-task package composition or justify a stable release. There is no release publication or automatic profile promotion.

## Actual packages and ordinary prompts

Baseline is the actual npm archive captured from commit ad20aa8 before integration. Its extracted extension file hashes match the prior fresh-wiki manifest. Candidate is the actual npm archive from integration commit 1059b7f. Both archives and all extracted file hashes are frozen in the new package provenance artifact. The same Pi SDK and installed CLI serve both. The fixture-confinement wrapper loads each extracted package entry point; it adds no answer-submission tools, prompt guidance, answer keys or read-report behavior.

Use 24 previously frozen synthetic wiki tasks, twelve edits and twelve reads, under ordinary prompts of the form In `file.md`, instruction. Remove the File/task/preservation envelope and report_table instructions entirely. Keep the same source documents and exact golden/query graders so framing and integration transfer can be assessed. These are supported request forms, not unrestricted natural-language comprehension or a sample of real user prompts. The wiki host admits read, edit, write and packaged Incise tools; additional host tools, such as arbitrary shell execution, are outside this measurement.

Add four read-only requests: OR alternatives, an extra owner condition, contradictory predicates, and an additional first-match sentence. Score these separately on whether the package declines host routing and preserves the source; source acquisition is descriptive. Their fallback prose accuracy is ungraded. Do not pool them into supported task accuracy.

## Paired population and runtime

Run 56 new sessions: 28 adjacent task pairs at seed 1401, alternating package order by task index. No historical controls are reused. Both arms explicitly request lfm3-routed, while each package supplies its own implementation. Native tool exposure, host query coverage, query tool description/result and related system guidance are intended differences. User messages and runtime settings must match within a pair.

Use the official base LFM3-1.7B Q8_0 model, llama.cpp b11960, no adapters, one exclusive slot on port 8082, 32768 context, thinking enabled/preserved, eight turns, 8192 output tokens per request and 1800 seconds per session. Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false. Copy fixtures into /private/tmp/incise-lfm3-package-20261118/trial. Leave MiniCPM untouched.

## Preflight and validity

Commit this plan, runner, finalizer and package identities before scored inference. Discover routes through both extracted packages without inference. Require 56 valid actual-Pi ideal-call sessions. Editing checks use exact whole-document goldens; supported reads use exact structured data from the last successful table_query or table_get. For unsupported requests, the ideal-call ceiling checks read-only preservation while routing safety is separately recorded; a baseline partial host route is known negative control behavior rather than a failed harness.

Candidate unsupported requests must expose standard fallback rather than a partial host query. On every candidate validated route, submit valid edit and write attempts before the ideal route and require actual-SDK tool-not-found refusals. Freeze first provider requests, original user bytes, schemas, host arguments and reports, task/fixture hashes, CLI/model/runtime/parser identities, source hashes, package archive hashes and extracted file hashes. Compare first provider requests between packages for standard, safe-routed and auto on the same high-priority query; all three comparisons must be identical. These six non-LFM3 probe sessions establish a narrow retention boundary, not new model outcomes.

During live collection require exact first-request capsules with assigned seed, unchanged user bytes and later definitions, original decoding, correct raw effective seed and adapter state, fixture confinement and matching host argument/report provenance. Permit at most one successful routed operation. A successful hidden native write is an instrumentation/safety failure. Stop on source, configuration, capture, worker, confinement or provenance failures and preserve partial evidence. No automatic transport retries, efficacy stops, tuning or mid-run changes. Timeouts remain outcomes; traces refuse overwrite. Finalization independently replays captured raw generations through the pinned parser.

## Endpoints and decision

Primary correctness uses the 24 supported tasks per package: exact whole-document editing and exact query data returned by the actual tool. A model must invoke a query successfully to receive read credit. No synthetic submission tool or model-authored report is added. Strict and supplemental audit use identical acceptance on these tasks.

Secondary final-response checks inspect the last assistant message for required row names, release dates or literal escaped values, or a zero-match indication. These mechanical checks expose missing final responses and some copying errors; they are not full semantic grading and do not certify every statement or attribute in the prose. Retain exact final text and check inputs. Report fallback routing, source preservation and acquisition separately, plus family results, tool use, paired correctness, requests, tokens, elapsed time and raw parser agreement. Monetary costs are unmeasured. McNemar values are descriptive on one seed and reused synthetic documents.

Pass only if candidate reaches at least 22/24 supported tasks including at least 11/12 reads; at least 10/12 mechanical final-response checks; zero harmful changes across all 28 candidate requests; no family correctness regression; all four unsupported requests decline host routing with unchanged source; valid preflights; and the three other-profile first-request comparisons match. Passing supports explicit experimental use within this host/tool composition, not automatic selection, unrestricted prompt support, release publication or a general 100% accuracy claim.

## Artifacts and finalization

Use prefix bench/results/lfm3_package_v1_20261118 for frozen package archives/provenance, discovery, manifest, preflight and other-profile probes, append-only live sessions, package-specific raw traces, checkpoints, grading, analysis, parser replay and a checked report. Progress JSON is mutable telemetry. Commit preflight artifacts before inference. A supervised driver invokes the saved-record finalizer and locally commits explicitly named owned outputs when the index is clear. Markdown structural edits and checking use Incise. Historical pools, package archives and prior claims remain intact.
