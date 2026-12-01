# SenseNova Hermes continuation experiment — 2026-12-01

## Scope and unchanged claims

This issue-73 development experiment addresses failures retained in the [everyday diagnostic](SENSENOVA_HERMES_EVERYDAY_20261201.md). It does not modify installed Hermes, published Incise defaults, core/schema/refusal behavior or model-server settings. All host and plugin changes run in private, hash-guarded copies with the earlier validated child confinement and public fixtures.

The published restricted 144/144 SenseNova/Hermes result retains its existing scope. Native iteration-limit summaries, direct tool discovery and ordinary post-edit validation require separate proof. Composition-wide live remeasurement remains necessary for broader support; CPU scripts are not model accuracy evidence.

## Native summary middleware repair

The pinned Hermes Chat Completions iteration-limit helper builds and sends a summary directly, bypassing the request middleware. The [isolated patch](hermes_iteration_summary_middleware_v1.patch) applies the same registered request middleware before each summary attempt, with the actual session/task/turn identity, logical API request ID and retry count. It covers this Chat Completions helper only, not the Codex or Anthropic summary paths. The builder refuses a changed host hash or replacement site and never writes to the installed source.

Six portable regressions exercise the frozen native function, the original bypass, corrected controls/identity on retries, separated task contexts, exception propagation without that attempted send, and guarded patch refusal. They do not change Hermes middleware framework exception semantics.

The [actual native-CLI CPU comparison](results/sensenova_hermes_continuation_v1_forced_comparison_20261201.json) forces the same one-iteration cap against a scripted local provider. The control makes two requests but traces one, omitting seed/output/parallel controls in its summary. The candidate traces both requests and preserves seed 239, cap 4096 and parallel calls false. Both leave documents unchanged and exit 1, as the native iteration-limit condition requires. Restored controls are not a successful workflow or zero-exit claim; no model inference occurred.

## Rejected schema injection and native eager replacement

The first direct-schema candidate appended standard definitions only to provider-visible middleware output. Its CPU pool stopped after one turn: the native dispatcher rejected both frontmatter calls as nonexistent because the handlers remained deferred. Files stayed unchanged; seven CPU turns and all live collection were unattempted. That failed pool and source remain immutable.

V2 attempted a host eager-tool configuration, but used the ignored key `tools.tool_search.mode`. The pinned host actually reads `tools.tool_search.enabled`. Its CPU document/resume checks passed through the existing bridge. The additional overlay observer incorrectly called normalized handler events direct wire invocations. The [correction](results/sensenova_hermes_continuation_v2_eager_candidate_20261201_cpu/correction_v2.json) supersedes that interpretation while retaining the raw pool and prior assertions. V2 established no eager-dispatch proof.

A V2 live attempt started before this observer error was found. It began 13 requests and completed 12 responses on the first metadata turn. The operator interrupted only the disposable Hermes child after identifying the absent direct menu, producing exit130 and a preserved correct document state. Three turns were unattempted. This [setup-aborted pool](results/sensenova_hermes_continuation_v2_eager_live_20261201/setup_abort_v1.json) is an invalid eager-treatment experiment, not a model accuracy or latency pass. It will not be resumed or relabeled.

The corrected V3 CPU candidate uses `tools.tool_search.enabled=off` only in private configurations. It checks the provider-visible function declarations before every request and refuses forwarding if the required native tools are absent. Its observer must inspect actual response call envelopes rather than normalized event names. New regression tests reject bridge-only and malformed menus. The copied plugin adds only fallback guidance and the same isolated chat-summary repair; published defaults and installed files remain unchanged.
