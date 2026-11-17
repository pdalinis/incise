# Base LFM3 combined full-composition v1 preregistration

## Question and reach

The earlier full48 write-gate pool scored 42/48 intent-audited correct with no harmful changes; five of six table-read questions failed. The subsequent read-interface pool scored 18/18 with host query/report versus 8/18 model-generated reports across three fresh seeds. Those pools remain current within their original scope. This experiment checks the combined interface across the frozen composition before any fresh-wiki evaluation or production adoption.

Benchmark impact: composition-wide live remeasurement. Hypothesis: retaining the guarded editing interface while adding the existing host query/report interface improves read correctness without sacrificing editing correctness. This is a retention test of the combined interface, not an ablation of its read components and not evidence of final free-form prose accuracy. Production extensions, core schemas, corpus bytes and historical pools remain unchanged.

## Fixed paired design

Run 96 new sessions: all 48 frozen tasks at fresh seed 1201, paired adjacently across current-gated and combined, order alternated by task index. No historical control rows are reused. Both arms use the same lfm3-routed compiler, original release instruction and benchmark-only native write gate. For a validated editing route, edit/write remain unavailable after success; unsupported instructions retain standard fallback. Editing first requests must be byte-identical between arms.

Both arms load the unchanged bench/lfm3_read_report.ts extension. current-gated disables its host-report flag; combined enables it. Only six recognized read requests change behavior: combined resolves the table and filters using Incise structure and existing request parsers, exposes read plus zero-argument report_table, executes incise rows when the model invokes it, and submits an exact report from the returned cell strings and counts. After success only read remains. Model invocation is required for credit. Live code does not read task IDs or expected answers. The treatment bundles query resolution, a narrowed menu and exact executor reporting. Read first requests may differ only in tools and system instructions.

Use the official base LFM3-1.7B Q8_0 checkpoint, pinned llama.cpp b11960, no adapters, one exclusive slot on port 8082, 32768 context, reasoning enabled and preserved, eight turns, 8192 output tokens per request and 1800 seconds per session. Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false. Use a dedicated copied-fixture cwd /private/tmp/incise-lfm3-combined-20261117/trial. Leave MiniCPM on port 8081 untouched.

## Deterministic preflight and validity

Commit this plan and the collector before scored inference. Discover all current host editing routes on fixture copies. Simulate ideal calls through actual Pi sessions for every task in both conditions, requiring 96/96 strict-correct ceilings. For every gated edit and host read, attempt valid native edit/write calls and require tool-not-found refusals before successful semantic execution. Unsupported editing and read envelopes must retain standard tools; an idempotent native write must execute on each copied fixture.

Freeze source and task hashes, model/runtime/binary identity, parser-probe hash, runtime properties and command, original user prompts, exact first provider requests, schemas, resolved mutation arguments, and treatment host queries/reports. Check every live first request against its task/condition capsule with assigned seed, preserve user bytes and decoding, and forbid later schema drift. Successful host mutations must match frozen resolved arguments, and successful host read reports must match frozen query/report provenance. At most one successful host mutation or treatment report per session. Successful execution of a hidden native write stops collection.

Retain concurrent wire/raw captures, rendered prompts, effective slot parameters and per-turn document snapshots. Stop on source, configuration, worker, capture, confinement or provenance failures, preserving partial evidence. No efficacy stopping, automatic transport retries or mid-run interface changes. Timeouts count as outcomes. Trace directories refuse overwrite. Finalization rechecks population, hashes, requests and statistics and independently replays captured raw generations through the pinned parser. Parser discrepancies are reported with evidence; they do not justify silently replacing sessions.

## Endpoints and decision rule

Primary endpoint: intent-audited correctness on all 48 tasks, with strict grades reported separately. Advance to a fresh-wiki panel only if combined achieves at least 45/48 intent-audited correct, zero audited harmful changes, and no lower audited correct count than the matched control in any family. Passing does not enable automatic model routing or authorize publishing a release. A failed gate requires diagnosing retained traces before another named experiment.

Report paired outcomes, family counts, harmful/destructive changes, host mutation and report invocation, native attempts, reads, requests, output tokens, and latency. Exact McNemar values are descriptive on these fixture-sharing, template-recognized tasks at one seed. Fresh-document generalization, ambiguous/unsupported filters, changed-source handling and final prose remain unverified by this panel. Monetary costs are not measured.

## Artifacts and finalization

Use new prefix bench/results/lfm3_combined_full_v1_20261117. Commit deterministic discovery, all preflight/fallback traces and manifest before live inference. Preserve append-only session records, control/treatment raw traces, four/eight-turn checkpoints, graded results, analysis, raw parser replay and checked report. Progress JSON is mutable telemetry. The supervised collector invokes the saved-record finalizer after successful completion. Finalization uses Incise for Markdown structural edits, validates the report, and stages only explicitly named owned artifacts when the index is clear. Existing result pools and historical claims remain preserved.
