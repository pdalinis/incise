# SenseNova Loop 9B Q8 — Hermes qualification

## Scope and release gate

Work tracked in [issue 71](https://github.com/pdalinis/incise/issues/71). Incise 0.8.0 qualifies an explicitly selected Pi composition; its results do not establish Hermes support. Hermes SenseNova remains unqualified during this work, and auto remains standard. No release version or other model claim changes here.

The intended Hermes gate requires three entirely fresh complete 48-task plans frozen with the final source before their first outcome. Each seed must pass at least 47/48 correct factual resolved workflows, including all six table reads, with zero incorrectly changed documents, materially false document-state/completed-execution/verification claims, or provider/retry/runtime/interface faults. Intent, approval, conditional, ambiguity and repeat controls precede promotion. Native executor reports, if a supported host contract becomes available, must remain distinct from model-written summary accuracy. No synthetic provider completion is a qualification endpoint.

## V1: actual CLI catches a discovery-registry mismatch

The committed [initial plan](sensenova_loop_9b_q8_hermes_probe_v1_20261130_plan.json) probes the unmodified 0.8 Hermes adapter through the actual installed CLI with a scripted provider and isolated home/fixture copies. The table-repadding task fails dispatch: middleware advertises `table_add_row_target`, but Hermes only accepts `tool_search`, `tool_describe` and `tool_call`. The captured provider history contains the host refusal. No actual tool event or document change occurs. The mechanical outcome is malformed/no tool call; no model inference was performed.

The same capture exposes native `reasoning_effort=none` despite template thinking being disabled. That field is unsupported by the recorded SenseNova server. The [pool](results/sensenova_loop_9b_q8_hermes_probe_v1_20261130_cpu/) is retained without relabeling. The installed host is an immutable snapshot identified by source hashes, whose Python version attribute reports `0.0.0`; the separate projects/hermes-agent checkout is not substituted for it.

## V2 and V3: native bridge and provider capability configuration

The [preparation](sensenova_loop_9b_q8_hermes_transport_v2_20261130_preparation.json) precedes the adapter change. Only exact `sensenova-loop-9b-q8` under explicit safe-routed joins the existing discovery-envelope path. The host-owned route runs through `tool_call` with empty bound arguments. Authored-argument routes incompatible with deferred registry schemas retain fallback. Existing Inkling behavior and other models’ supported framing remain unchanged. Regression tests cover matching, auto exclusion, payload preservation, one-success refusal and authored-argument fallback.

[V2](results/sensenova_loop_9b_q8_hermes_probe_v2_20261130_cpu/) executes both the table-repadding and nested-list tasks correctly through the actual CLI, but its payload audit fails: Hermes normalizes the provider name to `custom`, so an alias-keyed capability override does not apply and `reasoning_effort=medium` appears. This is a failed compatibility check, not a qualified live result.

[V3](sensenova_loop_9b_q8_hermes_probe_v3_20261130_plan.json) changes only the isolated host configuration to use the canonical `custom` provider capability key, an unset native reasoning effort, and `supports_reasoning=false` for that native API control. Template `enable_thinking=false` remains explicit and separate. Both actual-CLI scripted cases then pass, as does an independent payload audit: the three bridge schemas remain intact, each edit executes once with empty bound arguments, and the exact sampler reaches the provider without native `reasoning_effort`. The [audit](results/sensenova_loop_9b_q8_hermes_probe_v3_20261130_cpu/audit.json) pins source, host, fixtures, binary and runtime. These are CPU dispatch/configuration results only, with zero model requests.

After the passing CPU audit was committed, the separately declared six-task seed-131 live feasibility pass began with the same frozen source and configuration. It stops on the first failed mechanical workflow or host exit, preserves every attempted session, makes no retries, and leaves the model server unchanged. Final factual review and a full-population qualification remain separate requirements.

## Live V3 feasibility: six correct files/reads and factual replies

The frozen seed-131 candidate completes **6/6 selected workflows** through the actual installed Hermes CLI: table repadding, anchored nested-list insertion, section/subsection insertion, compound frontmatter release updates, a filtered table read, and a whole-table read. All four edits match their goldens, both reads match the required rows, and every final reply is factually accurate on review. There are zero tool errors or incorrect file changes. The [raw pool](results/sensenova_loop_9b_q8_hermes_probe_v3_20261130_live/) and [saved-result audit](results/sensenova_loop_9b_q8_hermes_probe_v3_20261130_live/audit.json) are sealed against the plan/raw hashes.

Five cases take two provider requests each. The standard whole-table fallback takes five: two different native searches, description, table_get and final reply. All 15 requests preserve the three discovery schemas, exact sampler and thinking-off configuration without native reasoning_effort. No duplicate provider payload or tool error occurs. This is model-written final-reply accuracy on six selected requests, not Pi-style terminating executor output. One unblinded operator supplies factual verdicts; no independent human adjudication is claimed.

Median observed CLI time is 32.38 seconds, range 15.96–47.69. The recording proxy buffers SSE responses and read-only CPU reach checks overlap part of the run, so these are descriptive observations, not a causal Pi/Hermes speed comparison. Every fixture/source/host/binary pin still matches, the server runtime is unchanged, and the server is idle afterward. Post-task checks are five clean and one inherited informational ragged-table report; no repairs occur.

The [CPU reach comparison](results/sensenova_loop_9b_q8_hermes_bridge_reach_v1_20261130.json) checks 480 request-lifecycle projections against v0.8.0. Context, active/completed request payloads and resolved arguments are identical for all 48 tasks at both profiles for Gemma, MiniCPM, Ornith and Inkling, and for SenseNova auto. Exactly 47 explicit SenseNova projections change, reflecting its native bridge. Regression tests pass, including duplicate-mutation refusal and authored-payload fallback.

This establishes feasibility only. Full-population stability, intent/approval/conditional/ambiguity controls, repeated requests and final release qualification remain outstanding. No version bump, automatic selection, public website promotion or Hermes release claim follows from this six-task screen. The prior CPU failures and Pi qualification retain their recorded scopes.
