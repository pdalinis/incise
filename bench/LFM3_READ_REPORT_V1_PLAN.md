# Base LFM3 host query report v1 plan

## Evidence and treatment

Replay of the six gated table-read sessions in the full-composition pool found one correct final report; submitting the last actual successful table_get output unchanged would score two correct. Four requests omitted required filters; the whole-table case retrieved correct cells but changed whitespace in its final report. The ordinal-table case eventually reported correctly. See lfm3_read_replay_v1_20261117.json; historical grades and bytes remain unchanged.

Benchmark impact: targeted live remeasurement of a combined read interface. Control model-report retains the current gated-profile fallback and model-supplied report_table fields. Treatment host-report recognizes only the exact known read envelope, resolves the requested table and filters using existing Incise parsers and current CLI structure, and replaces report_table with a zero-argument read-only query/report tool. Explicit whole-table requests may omit filters; ambiguous or unsupported instructions fall back. The model must invoke the tool for a report to count.

The treatment executes incise rows and constructs its report directly from the returned structured rows, columns and counts, preserving raw cell strings. Live code never reads benchmark answer keys. The model can still read the file, but cannot mutate it or overwrite a successful host report. The interface bundles routing, narrowed exposure and executor-built reporting; do not attribute any gain to one factor alone. It measures structured report submission, not correctness of the model's final free-form prose. Production profiles and core schemas remain unchanged.

## Fixed experiment

Run 36 new sessions: all six frozen table-read tasks, fresh seeds 1010, 1011 and 1012, both conditions paired adjacently and order alternated by task index plus seed index. Use the unchanged base official Q8 LFM3 checkpoint, pinned llama.cpp b11960, no adapters, one exclusive slot, 32768 context, original decoding, reasoning enabled/preserved, eight turns, 8192 output tokens per request and 1800 seconds per session. Leave MiniCPM untouched.

Original decoding remains temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false and cache_prompt false. Both arms use the same original user prompt. Tools and the added host-query instruction are intended treatment differences. Use a separate fixed copied-fixture cwd under /private/tmp/incise-lfm3-read-20261117/trial. No historical control sessions are reused.

## Preflight and validity

Commit the plan and collector before model inference. Simulate schema-valid ideal calls through actual Pi sessions for all six cases in both conditions. Require the unchanged source document and a correct report under the existing grader. Treatment reports must be explicitly tagged hostComputed and include resolved query provenance. Freeze first provider requests, schemas, original user text, host queries and exact executor reports into capsules. Paired requests may differ only in tools and system instructions.

Test raw-cell escaping, zero matches, compound filters, inconsistent count refusals, and unsupported/conditional framing. Verify base model/runtime/binary, empty adapter inventory and pinned parser probe. During collection, each first request must match its capsule with its assigned seed; all decoding, later schemas and user bytes remain checked. Treatment successful reports must match frozen query/report capsules, and may occur once at most. Successful execution of unavailable native writes stops collection.

Keep the validated concurrent wire/raw capture and all per-turn documents. Stop on configuration, capture, source, worker, confinement or host-report provenance failure, preserving partial evidence. No automatic transport retries, efficacy stops or mid-run changes. Timeouts count as outcomes; orphan traces refuse overwrite.

## Endpoints and artifacts

Primary endpoint: correctness under the same frozen read grader. Also measure report success, wrong-query versus wrong-report behavior, document mutation, read attempts, requests, output tokens and latency. Report each seed and matched task/seed pair; repeated seeds on six known tasks are diagnostic, not general wiki accuracy. Passing this panel requires a later full 48-task gate and fresh documents before adoption.

Use new prefix bench/results/lfm3_read_report_v1_20261117. Freeze deterministic preflight traces and manifest before live collection. Keep append-only sessions, profile-specific raw traces, graded checkpoints, final analysis, raw parser replay and a report. Progress JSON is explicitly mutable telemetry. Final reporting uses saved records without inference, verifies source/capsule/population/statistics, writes and checks Markdown through Incise, and commits explicitly named owned artifacts only when the index is clear. Historical pools remain preserved.
