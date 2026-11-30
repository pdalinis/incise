# Base LFM3 full-composition write gate v1 plan

## Objective and fixed population

Benchmark impact: full-composition live remeasurement of native write-tool exposure for the experimental lfm3-routed profile. The earlier eight-task/two-seed pilot increased successful route use and reduced audited harm, with only a one-session audited correctness gain. Validate that result across all 48 frozen tasks, including unsupported fallbacks and table reads, before considering fresh wiki evaluation or adoption.

Run 96 new sessions: all 48 tasks from the five frozen composition files, one fresh seed 912, routed-native and routed-no-native-writes conditions, paired adjacently with first condition alternating by task index. Use the original user framing and the original release-route sentence in both arms. The separate one-sentence release probe is independent; do not adapt this experiment's wording or task selection to its outcomes. Do not reuse historical control sessions.

The benchmark-only full gate recognizes all existing routed tool names. It removes only native edit/write after a host-resolved route is activated, keeps read and any reporting tool, and retains the normal standard surface when no route is compiled. Restore only previously hidden tools before a subsequent user request. Production profiles, automatic model selection, the CLI, schemas and graders remain unchanged.

## Runtime and isolation

Use the same base official LFM3 Q8_0 file, pinned llama.cpp b11960, Incise 0.5.0, 32768 context, one exclusive server slot and no adapters. Leave MiniCPM alone. Hold original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1.0, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false, cache_prompt false, thinking enabled and preserved. Use eight turns, 8192 output tokens per request and a 1800-second session wall timeout.

The full experiment uses its own fixed copied-fixture cwd under /private/tmp/incise-lfm3-full-20261116/trial. Both arms share that pathname. Deterministic preflight can run independently of the release probe without resetting its fixture. Live inference starts only after the release probe has completed validation and reporting; never run two model collectors against the exclusive slot simultaneously.

## Preflight and audit

Commit this plan and collectors before scored inference. Discover route eligibility from the unchanged host compiler on copies of every frozen task, recording actual selected tool names and resolved arguments; do not hardcode model-facing targets from task IDs. Unsupported tasks have no route. Freeze this discovery, then exercise all 96 profile/task combinations through real Pi sessions with simulated provider responses.

For routed tasks, require correct documents, one validated route success and matching host arguments. In gated deterministic sessions, request valid native edit/write operations first; require both to return tool-not-found errors without mutating the copy, then require the route to succeed. Fallback tasks exercise schema-valid ideal calls. Read tasks retain report_table and must submit the exact expected report without changing the document. Separately verify an idempotent native fallback write under an unsupported request in each condition.

Freeze first provider requests, definitions, original user text, system instructions, task/fixture/source hashes, runtime/binary and parser-probe hashes, server properties and command. Paired first requests may differ only in tool declarations; fallback pairs are identical. Successful routes must resolve identical arguments across arms. The SDK allowlist permits the same future tools in both arms without declaring them before registration.

During collection, match each live first request to its capsule, check later schemas and decoding, and validate every host route against its preflight arguments. Hidden native writes must never execute on routed tasks. Native writes remain legitimate on unsupported fallbacks. Preserve exact wire responses, rendered prompts, pre-parser generations, all tool attempts/results, per-turn documents and four/eight-turn checkpoints with the fixed concurrent raw observer.

## Endpoints, stopping and next-stage gate

Primary results: strict and unchanged supplemental intent-audited correctness, paired by task. Report harmful/destructive changes, per-family correctness, route attempts/successes, read/native-write attempts and successes split by routed versus fallback sessions, model requests, output tokens and latency. Keep quoted-empty-title and scalar-spelling audits separate; do not regrade history. Statistics are descriptive because tasks share fixtures and template-recognized instructions.

Finish all 96 configured slots without efficacy stopping or transport retries. Wall timeouts count as outcomes; grade changed bytes and retain partial evidence. Stop on source/configuration drift, missing completed-request capture, worker failure, off-target mutation, executed hidden native write or host argument drift. Preserve the evidence and use a separately named protocol if observation must change. Orphan trace directories refuse overwrite. Provisional summaries use only complete matched pairs.

Predeclared gate for advancing to fresh wiki evaluation: gated intent-audited correctness at least 45/48, zero audited harmful changes, and no audited correctness regression in any family relative to the paired ungated arm. Report strict results regardless. Passing does not enable automatic routing or establish fresh-document safety. A failure narrows the next debugging scope; do not modify the running conditions to meet the gate.

## Artifacts and completion

Use new prefix bench/results/lfm3_full_gate_v1_20261116. Preserve discovery, deterministic preflight and fallback traces and the manifest before live collection. Keep append-only session data, graded checkpoints, condition-specific raw traces, final analysis, raw parser replay and the report. Progress JSON is explicitly mutable telemetry.

After successful collection, independently verify population, capsules, source hashes, host arguments, per-family summaries and tool-choice counts, replay actual raw output with the pinned CPU parser and write/validate the report through Incise. Reporting performs no inference. Commit explicitly named owned paths only if the index is clear, preserving staged user work. Historical claims retain their original scopes. Fresh wiki tasks remain a subsequent separately named evaluation.
