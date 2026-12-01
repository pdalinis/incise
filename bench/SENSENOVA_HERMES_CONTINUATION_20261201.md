# SenseNova Hermes continuation experiment — 2026-12-01

## Scope and unchanged claims

This issue-73 development experiment addresses failures retained in the [everyday diagnostic](SENSENOVA_HERMES_EVERYDAY_20261201.md). It does not modify installed Hermes, published Incise defaults, core/schema/refusal behavior or model-server settings. All host and plugin changes run in private, hash-guarded copies with the earlier validated child confinement and public fixtures.

The published restricted 144/144 SenseNova/Hermes result retains its existing scope. Native iteration-limit summaries, direct tool discovery and ordinary post-edit validation require separate proof. Composition-wide live remeasurement remains necessary for broader support; CPU scripts are not model accuracy evidence.

## Native summary middleware repair

The pinned Hermes Chat Completions iteration-limit helper builds and sends a summary directly, bypassing the request middleware. The [isolated patch](hermes_iteration_summary_middleware_v1.patch) applies the same registered request middleware before each summary attempt, with the actual session/task/turn identity, logical API request ID and retry count. It covers this Chat Completions helper only, not the Codex or Anthropic summary paths. The builder refuses a changed host hash or replacement site and never writes to the installed source.

Six portable regressions exercise the frozen native function, the original bypass, corrected controls/identity on retries, separated task contexts, exception propagation without that attempted send, and guarded patch refusal. They do not change Hermes middleware framework exception semantics.

The [actual native-CLI CPU comparison](results/sensenova_hermes_continuation_v1_forced_comparison_20261201.json) forces the same one-iteration cap against a scripted local provider. The control makes two requests but traces one, omitting seed/output/parallel controls in its summary. The candidate traces both requests and preserves seed 239, cap 4096 and parallel calls false. Both leave documents unchanged and exit 1, as the native iteration-limit condition requires. Restored controls are not a successful workflow or zero-exit claim; no model inference occurred.

## Rejected schema injection and native eager replacement

The first direct-schema candidate appended standard Incise definitions to provider-visible middleware output. Its [CPU pool](results/sensenova_hermes_continuation_v1_direct_candidate_20261201_cpu/summary.json) stopped after one turn: Hermes rejected both advertised frontmatter calls as nonexistent because its dispatcher still considered them deferred. Files stayed unchanged. Seven CPU turns were unattempted and zero model calls were made. That failed pool and source remain immutable.

The V2 candidate instead uses the host-supported `tools.tool_search.mode=off` in each private configuration, keeping the native tool catalog and dispatcher synchronized. The copied plugin adds concise fallback guidance using only the standard tools already present; it does not invent API-only tools or expose unresolved target handlers. Native scope, handler checks and prepared-operation guards remain active. The private pinned Incise binary leads PATH for reproducible CLI fallback.

Ordinary native `md_check` availability requires an explicitly preloaded checker skill in this host. V2 keeps that activation contract and recommends the matching CLI for post-edit checks, without claiming the skill was loaded. This makes validation reachable without enabling implicit checker-skill activation.

The [V2 CPU audit](results/sensenova_hermes_continuation_v2_eager_candidate_20261201_cpu/audit_v2.json) passes all four metadata/table turns over 18 scripted requests with exact oracle documents, actual native direct dispatch, preserved resumed history and wire/trace settings. A separate overlay/dispatch audit verifies four frontmatter calls, two table-edit calls and a host-overlay hash identical to the forced-summary proof. These are the two previously observed failure families; list and approval workflows are outside this candidate scope.
