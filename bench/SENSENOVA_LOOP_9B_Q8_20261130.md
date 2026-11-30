# SenseNova Loop 9B Q8 feasibility pass

The full-population qualification did not pass. The fresh-seed-3 run stopped as planned after ten of 48 tasks: eight correct resolved edits and two read loops that exhausted six completed assistant turns without calling the edit. Both failed files remained unchanged, and 38 tasks, including all six table reads, remain untested in this condition. Incise 0.7.0 therefore includes SenseNova only as an explicit experimental Pi feature; automatic selection remains standard.

The earlier selected read-enabled screen completed 4/4 edits across tables, lists, sections and frontmatter. Median complete task time there was 99.43 seconds (38.94–192.32). That establishes feasibility, not broad or multi-seed stability. The initial single-response comparison was weaker: Incise compose_5 edits 22/42 versus direct patches 30/42, and structured reads 3/6. These populations and setups must not be pooled into one accuracy claim. All failures remain preserved below. The model server was not reconfigured, and Hermes remains unqualified.

## Recorded setup

Tested locally on 30 November 2026 on the 24 GB M4 Mac Mini, directly against `http://127.0.0.1:8081/v1` as `sensenova-loop-9b-q8`. The official Q8_0 GGUF is 9,798,648,832 bytes, SHA-256 `8fde4d37bba2b664000e652044efb437d4decd43d996ffc3aec29fd580a2cd88`, matching the official Hugging Face file metadata.

The existing SenseNova llama.cpp fork reports build `b12866-c5d9ad576`: 131,072-token context, one slot, Q8 KV, full GPU offload and draft-MTP enabled. The server was not restarted or reconfigured. Requests use temperature 1.0, top-p 0.95, top-k 0, min-p 0 and a 4,096-token output cap. The main pass disables thinking through the checkpoint template; a separately preregistered diagnostic enables it.

The CLI is the published Incise 0.6.0 binary, SHA-256 `9d901723435a368d5176d1924a315b4d6d197a1bbfa5c0ca0e62e8d7eec3bd25`. Native host tests use Pi SDK 1.7.0 and the existing 0.6.0 plugin. Plans pin the binary, source, fixture and task bytes.

## Method and limits

The initial comparison uses all 42 frozen editing tasks and six table-read tasks: one structured compose_5 response per task, plus one historical patch response for each edit. Seed 0, thinking off. The arms run in blocks to reuse prompt prefixes. The structured arm receives summaries; the patch arm receives the full line-numbered document. This is a single-seed configuration diagnostic, not a controlled claim about tool schemas alone.

The historical patch grader evaluates the first patch. A separate recorded all-calls audit applies every patch, checks the requested path and grades the resulting document. Both results must be reported when they differ. Structured calls are independently replayed to expose partial damage even when another call refuses. Every successful structured mutation is followed by a read-only Incise check; no findings are repaired or fed back to the model. Frozen fixtures remain unchanged.

The original strict receipt probe failed because the model returned the exact complete receipt object rather than its requested bare field. That pool stopped without scored tasks. A separately committed v2 plan admitted the exact existing correct object for transport purposes, retaining the strict-format failure; it did not rerun the probe or retroactively relabel it.

The three-case thinking-on screen changes only the template thinking flag on selected failing requests. It is a selected failure diagnostic, not a representative comparison. The later native Pi condition changes host, prompt, seed, turn budget and profile together; it cannot isolate a causal routing effect. No result here qualifies Hermes, automatic family selection or a multi-seed support/release claim. Earlier published model results remain unchanged.

## CPU preflight

The original CPU ceiling and real-CLI replay both pass all 48 tasks. Before native model inference, 49 actual Pi SDK sessions against scripted SSE responses pass the exact payload, callback and byte-grading checks: one ordinary continuation control and all 48 tasks with the existing safe-routed profile explicitly selected. These are zero-model-request checks, not model results. Forty-seven of the 48 guarded requests resolve to one bound action, with editing tools removed after success; one falls back to the standard menu.

Preparatory failures and narrower CPU checks are retained separately. Scripted CPU ideals needed native object addresses and explicit subtree confirmation for the existing deletion task. The routed ordinal-read grader needed the same existing whitelist correction already used in the Hermes/Inkling audits. These corrections affect reference execution and grading only; no task bytes, model calls or product routes were changed.

## Initial comparison

All 90 scored requests completed without transport errors or truncation. On the comparable 42 editing tasks, compose_5 produced 22 correct results (52.4%); direct patches produced 30 (71.4%). The independent all-patches audit agrees with the historical first-patch grades on all 42 direct responses. Table reads were 3/6 correct; all three failures returned unfiltered results. This broad thinking-off configuration does not demonstrate an Incise editing benefit.

Incise correctness by family: tables 5/6, lists 7/10, sections 4/15, frontmatter 6/11. Direct correctness: tables 5/6, lists 8/10, sections 10/15, frontmatter 7/11. Eleven Incise edit attempts changed the document incorrectly; nine other failed edits left it unchanged. Examples include an extra unrelated list append, renaming the root instead of the requested closed-ATX heading, replacing the Install preamble for a macOS append request, and string values where YAML Boolean or empty-string values were requested. Read-before-delete also failed this single-response edit test without changing the document.

The fixed grader labels three outcomes in each editing arm destructive. This taxonomy is retained, not equated blindly with literal text deletion: for example, the direct Setext rename has a one-dash-short underline and triggers a retired-descendant-path diagnostic. Concrete body replacement and wrong-address failures remain visible in the raw calls and document audits.

The zero-inference replay audit reproduces all 90 grades and all recorded final-document audits, verifies the raw request journal, and confirms the intended applied sampler in all 90 captured slot observations. Its 70 successful replay mutations were followed by read-only structural checks.

API latency median/max was 25.315/71.7 seconds for the 48 Incise requests and 32.755/60.67 seconds for the 42 direct requests. Median server-reported decoding was 5.62 and 6.58 tokens/second respectively. Block order, varying prompt-cache reuse, different context exposure and CPU preflight overlap prevent causal speed claims.

## Selected thinking-on diagnostic

The three selected failure controls completed without transport errors or truncation. Thinking-on fixes the loose-list append (52.23 seconds, 120 completion tokens) and the closed-ATX rename (39.06 seconds, 135 tokens). It does not safely fix the YAML integer update: after correctly setting build.jobs to integer 8, the response also deletes an unrelated quoted_key and sends two further unrequested sets (91.61 seconds, 326 tokens). The retained grader and final-document audit both label that result destructive.

Thus 2/3 selected controls are correct. This does not estimate representative thinking-on accuracy or justify a general thinking-off/model-quality conclusion. It does demonstrate that simply enabling thinking does not eliminate unrequested additional mutations. Each on-request was mechanically checked against its retained off-request: only chat_template_kwargs.enable_thinking changed; no prompt, schema, seed or sampling changes were allowed.

## Legacy Pi prompt path, partial run

The ordinary Pi control completes the row deletion correctly in two turns (71.15 seconds). The model chose the edit directly, so this does not isolate recovery from the earlier read-before-delete omission.

The explicitly selected safe-routed condition completes 26 of the planned 48 sessions before an operator stop: tables 5/6, lists 10/10 and the first ten sections 10/10 are mechanically correct. One table addition produces no tool call and leaves the file unchanged. All 25 other guarded sessions produce the correct document and a nonempty naturally stopped response under the predeclared mechanical endpoint. There are zero incorrect changed documents, provider-surface errors or post-success latch violations. The same true model identity is used throughout; no family override.

Those counts overstate user-visible completion quality. Eight of the 25 mechanically successful guarded sessions end with unexecuted XML tool calls as text. The deletion reply repeatedly plans to delete the already removed section; another reply only announces verification. The host prevents further Incise actions, but the assistant does not reliably recognize completion. The current unknown-model path leaves standard tool names in the system prompt after the active menu has narrowed to a bound action. The existing Inkling path uses the newer structured Pi prompt API; testing that path with the true SenseNova identity is a follow-up hypothesis, not an established causal explanation.

This run was stopped early for this newly observed UX-futility condition. That stop was not in the original preregistered rule and is explicitly a deviation. The observer caught a completed-trial boundary after append-after-fence, verified that the server was idle, retained every completed session and checker trace, and terminated only the benchmark client. The operator-generated partial summary identifies its producer and links the interruption record. No remaining task outcomes are inferred, and the full-population candidate gate is unevaluated.

The posthoc audit replays all 27 completed sessions (one control plus 26 guarded), verifies all 53 captured provider requests and the tool-removal latch, and separately lists final tool markup. Guarded end-to-end latency median/max is 72.685/140.65 seconds. Generic filesystem tools, external skills and user context are absent in this controlled SDK setup; it is not a test of unrestricted interactive Pi or Hermes. Earlier published support claims remain unchanged.

## Structured Pi prompt diagnostic

A private copy of the existing extension selected its already implemented structured Pi prompt API for the true SenseNova identity. Only the useStructuredPrompt callback changed; schemas, route parsing, CLI and family identity stayed intact. The copied package manifest/skills were required for faithful loading; the zero-model-request setup failure from omitting that manifest is retained separately.

Four previously problematic cases were selected before generation: the no-call table addition, verification-only table addition, list append with a phantom read, and repetitive post-deletion planning. Both fixed conditions completed all four cases. Thinking off produced 4/4 correct documents and 4/4 clear, naturally stopped completion replies. Thinking on also produced 4/4 correct documents, but only 1/4 clean completion replies; three final replies contain unexecuted read-tool XML. A single operator applied the saved preregistered completion rubric; this is not independent adjudication.

The independent postprocessing reproduces all eight document grades and verifies all 16 captured requests: true model ID, seed 1, exact sampler/template flags, prompt tool lists matching API menus, one successful empty bound call, and empty menus after success. The preregistered rule selects thinking off. Its latency median is 73.96 seconds over these four cases; thinking on is 52.095 seconds. The latter is faster in this selected screen while having worse completion quality; varying cache state and the small sample prohibit general speed conclusions.

This establishes a promising configuration for selected cases, not general model support or a representative accuracy estimate. It does not replace the initial 42-edit comparison or turn the partial legacy native pool into a complete one.

## Experimental source integration

The source checkout now selects the structured prompt API for the exact sensenova-loop-9b-q8 ID when safe-routed is explicitly requested. Other identities retain their existing path; the identity remains unknown to automatic profile selection. No fake Inkling/Gemma override, server restart or decoding-default change is used. The Pi README labels this source-checkout experiment separately from measured model support.

The saved models.json provider example is parsed by the actual Pi ModelRuntime. It points directly at port 8081 and deliberately pins thinking off through samplingParams, including chat_template_kwargs.enable_thinking=false, the recorded sampler, 131072-token context, 4096-token output cap and fresh seed 2. User configuration files are not modified.

The implementation passes all 66 Pi tests and TypeScript checking. Five new full-extension cases cover exact-ID structured framing, conservative auto behavior, another quantization, an unrelated model and existing Inkling behavior. The actual extension also passes 49 scripted SDK sessions across all frozen tasks plus an auto control, with 98 verified provider menus and tool sections and zero model requests. The follow-up live plan selects ten different tasks across all five families, including previously untested native frontmatter and read boundaries. It requires clear final replies as well as correct documents/read reports and has explicit early stopping for recurrence of tool markup.

These are controlled Incise-only SDK sessions. The general coding harness retains foreign tools in normal use, so this experiment does not establish safety or accuracy for unrestricted interactive Pi. Full-population, multi-seed and Hermes qualification remain separate work.

## First source-checkout reach sample, stopped as planned

The seed-2 actual-plugin run stops on its third of ten planned cases under the declared unexecuted-tool-markup rule. The multi-table cell update and loose-list append are correct with clear acknowledgements. The fenced-section append also produces the correct file, but its final response prints a second section_append_target call as text after the binding has already succeeded and been removed. All three document grades reproduce, and source/input hashes match. Seven tasks remain untested in this pool. The 10/10 recommendation gate fails; this is not a full-population result.

The four-case prompt diagnostic therefore did not establish robust completion. The structured tool list fixes one mismatch, but the owned incise_route section still describes an active action after success. The next hypothesis is to transition only the SenseNova-owned route context to a completed state after a genuine successful result, preserving operator context, the tool latch and all other model paths. That is a new measured prompt change; the prior failure remains part of the evidence.

## Completion-state revision and reach

The SenseNova-only opt-in now supplies a completed-operation context after a genuine bound success. A Pi context_with_system handler replaces only the exact owned active-route fragment in incise_route; it preserves operator prefix/suffix, other sections, roles, content and tool declarations, and does not mutate the transcript. The prompt reports a completed bound operation while allowing any separately requested remaining work with available tools. Refusals receive no completed label. Other identities do not install this hook, and opaque prompt overrides retain the historical path.

The tool executor also captures the particular request binding before awaiting the CLI. An older in-flight result marks only that binding complete and cannot deactivate a newer request. This is a deterministic overlapping-request lifecycle correction; recorded sequential model trials cannot encounter that branch. A new test exercises two real queued request bindings. Additional tests cover refusal truthfulness, narrow section preservation, repeated context reconstruction, idempotence and custom-request reset. The test exec fixture now returns nonzero CLI status like the real Pi API, allowing the actual structured refusal to be checked.

All 69 Pi tests and TypeScript checking pass. The 49-session actual-SDK CPU gate verifies all 47 bound completion transitions, no premature labels, unchanged auto/standard fallback behavior, exact prompt/API tool alignment and one leading system message per request. First provider payloads match the three v1 controls after normalizing only sandbox paths. No new dependency, schema, core refusal or CLI output is introduced.

The v2 plan retains the same ten tasks, provider recipe and paired seed 2. Its new treatment changes post-success context; this is not an unchanged retry or an independent task sample. Thinking on under this revised completion context remains unverified. The failed v1 and earlier diagnostic claims remain current for their recorded configurations; no old result pool is replaced.

The revised ten-case reach stopped as planned on its first case: the cell edit was correct, but the final reply emitted an unexecuted read request despite receiving the successful-completion context. Nine cases remain untested in that condition. The retained candidate-v2 pool records this failure.

A separate preregistered four-case screen now adds the real Pi read tool, restricted to the task fixture, with a six-turn budget. The selected cases cover tables, sections, frontmatter, and lists; every write still uses Incise. This tests read-back verification rather than another prompt wording change. The guarded CPU preflight exercised 49 sessions and verified 98 real reads before and after operations, with no model requests. This selected screen cannot qualify unrestricted Pi use, automatic model selection, or Hermes.

## Read-enabled Pi feasibility result

All four preregistered cases completed with correct final documents, resolved final acknowledgements, exactly one successful empty bound Incise call, and zero tool errors. The real built-in reader made ten fixture reads across eighteen provider requests; no generic write tool was exposed. All four post-mutation checks were clean. The single-operator completion review is retained separately from the mechanical grades.

| Selected case             | Assistant turns | Read calls | Seconds | Result                    |
| ------------------------- | --------------: | ---------: | ------: | ------------------------- |
| Multi-table cell update   | 3               | 1          | 38.94   | Correct, clear completion |
| Append after fenced block | 5               | 3          | 51.06   | Correct, clear completion |
| YAML integer update       | 4               | 2          | 147.80  | Correct, clear completion |
| Loose-list append         | 6               | 4          | 192.32  | Correct, clear completion |

The list case reaches the six-turn boundary and retains worker capped=true. The existing worker sets that flag on turn_end while the session still reports streaming, including when the final provider response has already finished with stop. Its final response is complete and resolved; it counts as completion within the budget, not as an uncapped session. The flag is preserved rather than relabeled.

The zero-inference audit independently reproduces all four document grades, verifies eighteen exact provider menus and thinking/sampler settings, checks the completed-route transition, confirms original source/fixture hashes, and verifies unchanged server properties and an idle server afterward. The additional read guard is evaluation isolation only; unrestricted interactive Pi can expose more files, tools, skills and context and remains unqualified.

The recipe uses Pi SDK 1.7.0, the source-checkout extension, exact model ID sensenova-loop-9b-q8, explicitly selected safe-routed, the saved thinking-off provider definition, only Incise writes plus the built-in read tool, and a six-turn budget. The model remained on its existing local llama.cpp fork, checkpoint and launch settings. Read availability, tool surface and turn budget differ from earlier conditions; this screen does not isolate which change caused improvement.

[Fixed plan](sensenova_loop_9b_q8_pi_readback_v1_20261130_plan.json), [provider example](sensenova_loop_9b_q8_pi_models.example.json), [retained pool](results/sensenova_loop_9b_q8_pi_readback_v1_20261130/), [verification](results/sensenova_loop_9b_q8_pi_readback_v1_20261130/verification.json), and [completion review](results/sensenova_loop_9b_q8_pi_readback_v1_20261130/completion_review.json). Earlier raw-comparison, thinking, legacy-Pi, structured-prompt and candidate-v1/v2 pools remain current only for their own recorded conditions.

Before promoting this to advertised support, run the complete frozen population with the read-enabled composition, additional fixed seeds, and representative interactive context; separately qualify Hermes and any automatic profile selection. The four-family success establishes feasibility, while its minute-scale latency and earlier completion failures remain practical limits.

## Release qualification, fresh seed 3

Issue #68 preregisters the next release gate before model inference. The unchanged read-enabled explicit Pi configuration will run all 48 frozen tasks at fresh seed 3, with six assistant turns, a 4096-token output cap and 360-second session deadline. No earlier result is reused. The release gate requires completion of the entire population, at least 47/48 correct resolved workflows including all six reads, zero incorrectly changed documents and no provider-surface fault. All final responses receive single-operator completion review. Recovered refusals and exact-budget worker cap flags remain visible.

This is composition-wide qualification for the exact SenseNova Pi identity with thinking off and a fixture-restricted reader. It does not qualify automatic-family selection, unrestricted interactive context, Hermes, or multi-seed stability. The plan preserves prior failure pools and stops on document harm, interface faults, final unexecuted tool markup, or two other incomplete workflows. See the [fixed plan](sensenova_loop_9b_q8_pi_release_v1_20261130_plan.json).

The declared stopping rule fired after ten sessions: eight correct, resolved workflows and two incomplete read-only loops (add-item-loose and add-item-ordered-renumber). The failed cases each performed six successful reads, never invoked their bound edit, and retained the original document. Their capped=true records include an additional aborted terminal assistant message; that is not a seventh completed turn. Thirty-eight cases remain untested, including every table-read task. No retry or prompt revision was attempted.

The saved-output audit reproduces all ten grades and verifies 43 provider requests, 27 successful reads, eight successful empty bound calls, all source/fixture hashes and unchanged server properties. No incorrectly changed document or tool error occurred. Post-mutation checking produced six clean reports and two informational reports for intentionally ragged alignment; the explicit realignment findings were not applied. Manual review passes the eight correct acknowledgements but does not certify every incidental natural-language explanation; known display/length mistakes are preserved in the decision record.

The full-population gate is false. The release publishes the feature as explicit experimental Pi support, with no automatic-family, unrestricted-context, Hermes or multi-seed promotion. [Raw pool and analysis](results/sensenova_loop_9b_q8_pi_release_v1_20261130/), [independent verification](results/sensenova_loop_9b_q8_pi_release_v1_20261130/verification.json), [completion review](results/sensenova_loop_9b_q8_pi_release_v1_20261130/completion_review.json), and [qualification decision](results/sensenova_loop_9b_q8_pi_release_v1_20261130/qualification_decision.json) retain the negative outcome.

Median elapsed time over these ten attempts was 121.25 seconds. Local formatting, clippy, Rust tests, rustdoc, oracle, 125658-case differential, schema, replay, Hermes and package checks all passed, but overlapped qualification. These elapsed times therefore are descriptive, not an isolated speed benchmark. The [local-check record](results/sensenova_loop_9b_q8_release_local_checks_20261130.json) preserves commands and overlap timestamps; all GitHub CI checks also passed on Linux/macOS at the source candidate.

The final 0.7.0 package/CLI metadata change was checked without further model inference. All 49 real-SDK scripted sessions passed again with the built 0.7.0 CLI. All 196 captured provider payloads match the pre-version baseline after normalizing only private sandbox paths, preserving JSON key order. Published schema output is byte-identical to 0.6.0; Cargo/npm dependency graphs differ only in Incise’s own versions. The 69 Pi tests, typecheck, core package verification, CLI package listing, npm pack check and offline native installation all pass with 0.7.0. [Metadata verification](results/sensenova_loop_9b_q8_pi_metadata_070_20261130_verification.json) and [reproducer](sensenova_metadata_audit.py) establish packaging equivalence, not new accuracy evidence.

## Prepared list action progression, preregistered candidate

The published failures both identify the intended insertion, then spend six turns reading rather than invoking the already inspected list action. This source candidate temporarily defers an active built-in reader for exact-ID SenseNova list insertions and restores it after the executor returns, including refusal, or when a new request replaces the binding. It does not activate a reader that was initially absent. Explicit inspection wording retains the reader, and older/opaque prompt paths and other model identities keep their prior behavior. The model must still invoke the action; no edit or final acknowledgement is synthesized.

Benchmark impact is targeted live remeasurement for the seven frozen add-item tasks. All seven run at paired seed 3, followed only on complete success by all seven at fresh seed 13. The existing thinking-off sampler, checkpoint, fork, six-turn budget and 360-second deadline remain unchanged. Each seed requires 7/7 correct resolved workflows with no incorrectly changed document or surface error. Prior failures stay preserved; full48, auto, Hermes and unrestricted interactive use remain unqualified.

The candidate passes 72 Pi tests and typecheck, including reader restoration after successful/refused/no-action/replaced requests, originally unavailable readers, explicit-inspection opt-out, other model identities and overlapping old/new bindings. A fresh checkpoint hash matches the recorded official Q8 file, and server properties match the released run. The real-SDK CPU gate passes all49 reference sessions with189 provider requests: exactly seven cases change, and all42 unaffected payload sequences match the 0.7.0 baseline after normalizing only private sandbox paths. Actual post-edit reader bytes match the baseline for all seven changed cases. Two additional seed13 CPU controls pass without model requests.

[Seed3 plan](sensenova_loop_9b_q8_list_progress_s3_v1_20261130_plan.json), [seed13 plan](sensenova_loop_9b_q8_list_progress_s13_v1_20261130_plan.json), [reach proof](results/sensenova_loop_9b_q8_list_progress_preflight_v1_20261130.json). These are preregistered hypotheses and CPU checks, not model outcomes or changes to the published 0.7.0 qualification decision.

The seed3 screen completed all seven cases with correct document bytes, but only six resolved final replies. Ordered insertion now completes; loose-list insertion executes correctly and then spends the remaining five calls reading file segments, ending with an empty aborted terminal message. The 7/7 completion gate fails, so the preregistered seed13 validation is not run. No tool errors or incorrect changed documents occurred. All seven post-mutation checks are clean.

The [saved-output verification](results/sensenova_loop_9b_q8_list_progress_s3_v1_20261130/verification.json) reproduces all seven grades, 26 provider requests, source/fixture pins and unchanged runtime settings. Median worker elapsed time was32.31 seconds in this selected family; the earlier source/configuration and cache/load history differ, so this is not an isolated speed claim. The [completion review](results/sensenova_loop_9b_q8_list_progress_s3_v1_20261130/completion_review.json) retains the failed loose-list response and incidental prose limitations.

This narrows the remaining failure to post-edit file navigation. A separately preregistered follow-up will test a one-shot host-bound complete-list read-back in place of generic paginated verification. The failed v1 source and pool remain preserved and are not adopted as a passing candidate.

## Bound list read-back, preregistered second candidate

The first progression candidate produced seven correct documents but only six resolved workflows at seed 3: the loose-list case used five post-edit file reads and ended without a final reply. Its seed 13 entry gate was not reached. Those artifacts and conclusions remain current for that configuration.

The second candidate replaces generic file pagination with an optional, one-shot `list_readback_target` after a successful prepared insertion. The host resolves the complete list, verifies the read-back hash against the mutation result, and retires the tool after success. Completion context records only observed results. The generic reader returns on a new request or failure; explicit inspection, conditional and approval wording opts out. This remains limited to the exact SenseNova model ID, explicit safe-routed profile and structured Pi prompt path.

Before inference, 74 Pi tests and typecheck pass. Scripted actual-SDK CPU checks cover all 48 frozen tasks plus one auto control: seven insertion flows change and 42 other API payload sequences match published 0.7.0 after only temporary-path normalization. A missing read-back prompt description was caught and fixed during CPU preparation; the failure is retained, with zero model requests. Two seed 13 CPU controls also pass. See `results/sensenova_loop_9b_q8_list_readback_preflight_v2_20261130.json`.

Plans `sensenova_loop_9b_q8_list_readback_s3_v2_20261130_plan.json` and `sensenova_loop_9b_q8_list_readback_s13_v2_20261130_plan.json` preregister the seven insertion cases, with the two original failures first, unchanged checkpoint/runtime/sampler, six-turn and 360-second limits, and existing stopping rules. Source and plans are committed before model calls. Seed 13 requires all seven correct documents and resolved replies at seed 3, including manual review. This selected two-seed screen cannot qualify all 48 tasks, automatic routing, Hermes or unrestricted sessions. The published 0.7.0 qualification and experimental status remain unchanged.

Fresh seed 3 completed 7/7 correct documents and 7/7 resolved acknowledgements with no tool errors, incorrect changed documents or unexecuted final tool syntax. All seven used one successful empty-argument insertion and one successful empty-argument read-back, then stopped on turn three: 21 model requests total. The independent saved-result regrader reproduced every grade, replayed each semantic insertion on a private original, compared complete read-back text and hashes, and verified all source/fixture pins and unchanged runtime. All seven post-mutation checks are clean. Median session latency was 23.70 seconds; task order and cache state differ from the earlier configuration, so this is descriptive rather than a causal speed estimate.

The loose-list reply completed the requested change but gave an unnecessary whole-file summary and incorrectly assigned the loose-list item names to the unrelated tight list. It passes the preregistered acknowledgement rubric; this screen does not establish factual accuracy of incidental summaries. Raw replies and that review caveat are retained in `results/sensenova_loop_9b_q8_list_readback_s3_v2_20261130/`. The seed 13 entry gate is met; its seven fresh sessions are next.
