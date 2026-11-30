# Base LFM3 pending-read exposure v1 preregistration

## Hypothesis and reach

The packaged ordinary-prompt run finished at 16/24 structured-task correctness for the integrated candidate versus 15/24 for its previous-package control. Candidate had zero harmful changes but failed its adoption gate. It omitted two edits after eight raw reads, bypassed the host query on six read questions, and called the query before seven more raw reads on one question with no final answer. Mechanical final-response checks nevertheless passed 11/12, so structured-tool uptake and final prose must remain separate endpoints.

Hypothesis: when a host already validates and binds a complete request, leaving raw read available lets this model avoid or postpone the resolved action. Removing read only while that action is pending may increase successful route use and recover omissions. This experiment tests pre-action availability only. Read is immediately restored after success, so post-success loops remain possible and can be diagnosed separately.

Benchmark impact: targeted live mechanism remeasurement, with a shared tool-composition change considered across the selected edit/read routes. The same frozen packaged integration runs in both arms. A benchmark-only wrapper changes read availability without changing tool descriptions, results, prompts or system instructions. No production profile, core code, historical pool or automatic model selection changes in this step.

## Fixed panel and paired arms

Use nine prespecified tasks from the existing synthetic wiki panel: fresh-remove-component and fresh-clear-title; fresh-read-high-priority, fresh-read-compound, fresh-read-escaped-pipe, fresh-read-hosts, fresh-read-release-owner, fresh-read-release-compound and fresh-read-quoted-or. The first two are stalled edits, the next six were raw-read bypasses, and the final read had a successful query followed by repeated reading. This is a selected failure panel, not a general wiki sample.

Run 36 new sessions: each task at fresh seeds 1501 and 1502 in read-available and read-hidden-until-success, adjacent pairs with order alternated by task plus seed index. Control retains the integrated profile exactly. Treatment removes native read only when one of the frozen package’s known validated routes is activated. It restores read after successful route completion and before a new user request. It restores only a read that was present beforehand and preserves other tools. Both arms keep existing native edit/write gating. Unsupported requests keep standard fallback.

Both conditions load the same byte-identical npm archive from the previous candidate integration, retained under the new prefix with its original hash and extracted file hashes. User messages retain the ordinary In `file.md`, instruction form. First provider requests must be identical after removing read from the control tool declarations. No historical model controls are reused, and no extra hint tells the model that read is hidden.

## Runtime and budgets

Official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, one exclusive slot on port 8082, 32768 context, reasoning enabled/preserved, eight turns, 8192 output tokens per request and 1800 seconds per session. Original decoding: temperature 0.6, top_k 0, top_p 0.95, min_p 0, repeat_penalty 1, repeat_last_n 64, presence_penalty 0, parallel_tool_calls false and cache_prompt false. Leave MiniCPM on port 8081 untouched. Use /private/tmp/incise-lfm3-read-gate-20261118/trial as the fixed copied-fixture cwd.

## Deterministic preflight and validity

Commit this plan, wrapper, adapter, finalizer and package identity before scored inference. Require 18 actual-Pi ideal-call ceilings, one per task and condition at the first seed. Before each route, submit valid edit/write calls and require tool-not-found results in both arms. In treatment, submit a valid read and require tool-not-found before success. Then execute the bound route and require a successful raw read afterward. All intended edits must match whole-document goldens; read data must match exact source rows, columns and counts.

Also run eight actual-Pi fallback sessions over the four unsupported requests from the previous package run, in both conditions. Require byte-identical paired first requests, full standard fallback, successful raw reads and unchanged sources. Unit checks cover new-request restoration, success restoration, preservation of foreign tools, control identity, and never adding a read that was absent. The experiment module must not reconfigure earlier benchmark modules when imported.

Freeze all source/task/fixture hashes, exact package archive and extracted file hashes, model/runtime/CLI/parser identities, original user bytes, first requests, schemas, host arguments/reports and server command/properties. Live requests must match their capsules with the assigned seed, including unchanged later tool definitions and decoding. Treatment may expose only the resolved tool initially and read after success in the measured host with read/edit/write plus Incise. Other host tool compositions are outside scope. Actual execution of a hidden pre-route read or any hidden native writer stops collection. Unavailable attempts are model behavior and count separately.

Retain per-turn documents, requests, raw/wire/slot captures, rendered prompts and host provenance. Stop on source, configuration, worker, capture, confinement or provenance failure, preserving partial evidence. No efficacy stops, transport retries, tuning or mid-run changes. Timeouts count as outcomes; traces refuse overwrite. Finalization checks the exact population, statistics, request capsules and raw parser replay without inference.

## Endpoints and decision

Primary endpoint: exact structured-task correctness across 18 task/seed observations per condition. Edits use exact whole-document goldens; read credit requires a successful query returning the exact source answer. Strict and supplemental audit use identical acceptance. Report successful routed operations, raw read attempts and successful reads before versus after route success, requests, generated tokens, elapsed time, harmful changes, paired outcomes, each seed and each family. Monetary costs are not measured; McNemar values are descriptive for selected tasks and repeated seeds.

Secondary final-response checks retain the previous mechanical required-name/date/raw-value or zero-match checks. These do not certify every prose claim. Report post-route reading separately, including successful queries with missing final responses. Hiding read until success does not itself solve those continuations.

The targeted follow-up gate requires at least 16/18 exact correct, all four edit trials correct, at least 12/14 structured reads correct, at least 12/14 mechanical final-response checks, zero harmful changes, no family correctness regression against fresh controls, zero successfully executed pre-route raw reads in treatment, and all fallback checks passing. Passing advances to a broader retention test, not adoption or automatic routing. The failed packaged-integration gate and all previous claims remain current within their original scope.

## Artifacts and reporting

Use new prefix bench/results/lfm3_read_gate_v1_20261118. Preserve the same package identity in both arms, frozen discovery, 18 route ceilings, eight fallback traces and manifest before inference. Store append-only sessions, condition-specific raw traces, four/eight-turn checkpoints, graded results, final text checks, analysis, parser replay and checked Markdown report. Progress JSON is mutable telemetry. The supervised driver runs the saved-record finalizer after successful collection and locally commits only explicitly named owned outputs when the index is clear. Use Incise for Markdown structure and checking. Never overwrite historical pools or their reports.
