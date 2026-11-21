# LFM3 focus package integration draft

## Status and activation

The package now contains an explicitly enabled focus preview with repaired SDK-level invalidation. It was first prepared on an isolated local branch and then brought onto the working branch with automatic selection disabled. The earlier wiki comparison was administratively closed at nine completed trials after an independent public-fixture SDK probe exposed the state bug; all trial records remain retained without a comparative efficacy estimate.

The preview requires both INCISE_PROFILE=lfm3-routed and INCISE_LFM3_FOCUS=1. Without the second opt-in, the existing profile setup path remains in use. Other profiles do not register the focus layer. Optional INCISE_LFM3_NAVIGATION=bounded adds the separately measured index-head/search guidance; its default is default. These opt-ins are for integration testing. They do not enable automatic LFM3 selection, change provider sampling/cache settings, or add EOF metadata. A missing or rejected binary follows the existing initialization/doctor path.

## Package behavior

The package installs its focus pre-hook before existing route setup and fallback activation after it. Recognized old routes retain their exclusive tool menu. Unresolved requests can discover a Markdown target with md_focus, then use flat tools bound to its actual file, structure and source hash. A successful write consumes the binding. An explicit standard escape remains available for unsupported prose/new-document operations. Original user constraints and structured-editing policy still apply.

The engine retains stale-read checks, same-file serialization, confirmation requirements and concurrent-operation exclusion. Focus attempts invalidate idle bindings at tool_execution_start, before SDK schema rejection or truncated-call refusal, as well as at the later tool_call hook. All focus/escape tools declare sequential execution, preventing a parallel batch from installing an earlier valid binding after a later invalid attempt. Dynamic descriptions identify the bound file and exact structure. Doctor reports the preview layer and its registered static tools. The new module belongs to the package file allowlist.

## Validation completed

The original package draft passed ninety-two Pi tests, type checking, the twenty-file package-content check and six actual-SDK cases in its extracted archive: five negative refocus cases and one successful two-file edit. Two copied-archive mutations independently remove early invalidation or sequencing; each fails at the source-preservation assertion. See bench/results/lfm3_focus_sdk_state_v2_20261121.json for that immutable archive evidence.

A subsequent full forty-session teacher panel compared the repaired wrapper and that archive across all twenty original wiki workflows. Every provider request byte, tool result and final file map matched; see bench/results/lfm3_focus_package_equivalence_v1_20261121.json. This is scripted equivalence on the frozen teacher population, not inference accuracy or proof of every host/lifecycle branch.

The new bounded-navigation candidate passes ninety-four Pi tests and a new forty-session installed-archive teacher ceiling. Both variants retain identical prompts and schemas except the exact final navigation-guidance suffix. The native parser preflight, actual-SDK safety and lifecycle checks are recorded separately for this new named candidate. No completed whole-wiki model comparison or release pass follows from these CPU checks.

A broader installed-archive retention check now passes all 49 selected fast-path/profile cases across 98 actual-SDK CPU sessions and 188 provider-request pairs. Every provider request byte, complete tool/model result and final document matches the frozen completion-guidance package; saved-wire cases also match their original retained outcomes. Groups: {"ideal-calls": 22, "other-profile": 3, "recorded-wire": 24}. All 9 unsupported/lifecycle fallback cases in the original 58-case panel remain explicitly outside equivalence because the general focus interface changes that fallback. See bench/results/lfm3_focus_fastpath_retention_v1_20261121.json. This proves retention on the original supported population, not new model efficacy, latency or unchanged unsupported behavior.

## Required before promotion

The earlier comparison is terminal and the initial installed-archive safety checks pass. Keep the preview opt-in off by default. Replay full actual-SDK provider requests, tool results and final documents against the evaluated wrapper across all workflow cases, failure/lifecycle branches and prior fast paths. Preserve all new evidence under named result pools. If the wrapper and package differ, resolve the difference and repeat the appropriate preflight before making any measurement claim.

Resolve native-reader, navigation/date and instruction-loading differences between the controlled copied-wiki host and the intended real host. EOF remains host-owned in this draft and needs a separate adoption/integration decision after new complete measurement. Validate the intended Hermes host separately; no Hermes support follows from Pi source tests. Complete whole public operation-family model measurement, independent safety/preservation review and scoped release documentation before advertising support. The active goal remains unchanged and incomplete.

## Hermes port boundary

Static inspection of the local Hermes checkout found a different execution boundary from Pi. Its sequential dispatcher parses raw tool arguments before dispatch; malformed JSON can produce an error and skip the dispatch path that fires pre_tool_call. A port that resets only in that hook or only inside md_focus would therefore miss the same class of stale-binding failure. Unknown ordinary plugin tools currently form sequential barriers, but this must be exercised with real valid/invalid batches rather than assumed from provider parallel_tool_calls settings.

The port needs invalidation tied to the raw assistant focus attempt, current-schema validation in the actual handler, per-session/task/request state, the existing Hermes permission guards and same-file queue, source hashes and consumed selections. Required actual-host tests include malformed/truncated calls, batched refocus, cancellation, sibling sessions and next-user lifecycle, followed by all-family schema/result/document equivalence and host-specific model workflows. See bench/results/lfm3_focus_hermes_port_audit_v1_20261121.json for inspected source identities. This is a static port audit; no Hermes focus implementation or model support is established.
