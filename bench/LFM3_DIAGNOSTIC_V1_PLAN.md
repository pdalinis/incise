# LFM3 diagnostic experiment v1

## Question and status

Preregistered on 2026-11-13, after inspecting the original smoke run and before new diagnostic outcomes. Tracking issue: https://github.com/pdalinis/incise/issues/61. Separate two hypotheses: extra turns permit recovery from inspection/refusal overhead; released safe-small schemas and exact list/frontmatter reads reduce argument mistakes. This is a targeted mechanism study selected from observed failures, not an unbiased new estimate of overall model accuracy. Benchmark impact: composition-wide live remeasurement for the profile condition; no product behavior changes.

## Population and conditions

Freeze these eight tasks: add-row-aligned-repad (positive control); add-item-paren-delimiter and add-item-mixed-markers (marker contamination); insert-release-at-top and insert-troubleshooting (inspection/turn exhaustion); insert-subsection-last (placement semantics); clear-title and release-bump (value quoting). Keep fixture bytes, task instructions, graders, and the original shared user prompt unchanged. Use paired seeds 201 and 202.

Compare explicit INCISE_PROFILE=standard (eight Incise tools) with released INCISE_PROFILE=safe-small (twelve simpler tools, including list_get and frontmatter_get). Both retain the same native read/edit/write tools. Use every published tool in the selected profile without task-specific pruning, resolved addresses, filled arguments, or routing. Safe-small is a bundled interface treatment, so this study cannot isolate its naming, schemas, added reads, or prompt-size effects from one another. Neither profile is newly tuned for LFM3. The original no-Incise arm remains historical context, not a fresh paired control here.

## Turn budget experiment

Collect the fixture state after the fourth completed assistant turn and its tool results, then permit that same session to continue through at most eight assistant turns. The model never receives a turn-budget hint. A session ending naturally before four turns supplies the same final state for both budgets. This yields the exact common-prefix counterfactual of stopping at four versus allowing eight, without paying to generate the first four turns twice. Record every request, completed turn, tool result, file snapshot, elapsed time, and actual provider-request count. Empty canceled assistant placeholders do not count as inference turns.

Eight tasks times two seeds times two profiles produce 32 live sessions and 64 budget checkpoints. These checkpoints share trajectories and are not independent trials. Compare budgets within each profile and profiles at each budget. Alternate profile order by seed parity within each task. Persist the turn-four snapshot before any continuation so a later worker failure cannot erase it.

## Fixed runtime and limits

Retain the official LFM3-1.7B Q8_0 revision cd0c74c575b5c416f3011b5b4c298077f26ca8c2, llama.cpp b11960, dedicated loopback port 8082, Pi 1.0.4, and Incise package/binary 0.5.0 from the original manifest. Verify model/runtime/binary hashes. Keep reasoning enabled, preserved thinking, temperature 0.6, top_p 0.95, top_k 0, min_p 0, repetition penalty 1, presence penalty 0, serial tool calls, cache_prompt=false, 32768 context, and 8192 completion tokens per request. Keep skills, project context, persistence, compaction, and agent retries disabled. Recreate the same marked fixture directory pathname each session; all tools remain confined to that copy.

Set one 1800-second wall limit per eight-turn session, equally for both profiles, to permit the extra turns. This differs from the original run's 900-second limit, so do not interpret new-versus-old accuracy or latency as a controlled turn-budget comparison. Within this run, both budget endpoints share the same session wall limit. A wall timeout remains a scored failure when the task is incomplete; report execution status separately and never hide changed final bytes or silently drop slow samples. Retry once only on a connection/HTTP transport failure before any completed model turn; retain every attempt. Model mistakes, token-limit stops, refusals, and generation wall timeouts do not earn retries.

## Scoring audit

Keep the frozen strict grader primary. Independently record a limited supplemental intent audit for three already identified cases; never overwrite old outcomes. For clear-title, accept only a single title key holding an empty spelling, null, or a normally single/double quoted empty string, with every other byte unchanged. For release-bump, accept a single version=0.5.0 and released=2026-09-12, each plain or normally quoted, with every other line unchanged; placement of the newly introduced released key within frontmatter is free. Literal embedded quotation marks remain wrong. For insert-nested-ratelimits, accept only the exact documents produced by the existing ideal insertions with the new Rate limits child either first or last under API; all other bytes must match. Apply these rules equally to all archived smoke attempts and new checkpoints. The third case is audit-only and is not added to the live population. Freeze and test these rules before new inference.

## Preflight and decision rules

Require all eight tasks to pass ideal-call ceilings through each released profile. Assert native file-tool metadata matches between profiles and Incise schemas match the chosen binary's profile. Verify fixture confinement, metadata capture, and turn-four snapshots using a purpose-built non-model probe; run a non-scoring transport check only if necessary. Freeze a manifest with source/task/fixture/prompt/schema hashes, decoding, model/runtime identifiers, source/preregistration commits, exact commands, and checks. Commit this plan before new live outcomes.

For each of four cells, report strict and supplemental correctness, harmful changes, destructive changes, actual requests, successful mutation turn, refusal/argument mistakes, native bypass, list_get/frontmatter_get use, and latency/tokens. Report paired discordances and exact McNemar descriptively with the task-selected, repeated-seed caveat. Budget evidence requires observed corrections after turn four, not merely more calls. Profile evidence requires better paired outcomes and traces consistent with reduced argument/inspection problems. Report regressions and additional damage from later turns. Do not promote a profile or change the original smoke claim from this targeted study.

## Stopping and artifacts

Finish all 32 scheduled sessions without efficacy-based early stopping. Stop for a broken schema, model/configuration mismatch, confinement failure, or missing/invalid checkpoint instrumentation. Preserve raw attempts before stopping. Do not tune prompts, tools, decoding, time limits, or scoring in response to these outcomes.

Save new immutable audit, preflight manifest, raw session/checkpoint records, graded checkpoints, and final analysis under bench/results/lfm3_diagnostic_v1_20261113. Store per-request and per-turn traces separately under the same prefix. Resume only records with matching manifest/source hashes. Save a clearly provisional progress summary after each completed matched profile pair so status does not depend on the final trial. All earlier evidence and the failed original smoke gate remain unchanged; the original 960-trial campaign stays unrun.
