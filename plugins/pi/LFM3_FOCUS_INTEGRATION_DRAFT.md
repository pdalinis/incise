# LFM3 focus package integration draft

## Status and activation

This isolated draft extracts the evaluated focus adapter into the Pi package and repairs SDK-level focus invalidation. It is preparation for package validation. The earlier wiki comparison was administratively closed at nine completed trials after an independent public-fixture SDK probe exposed the state bug; all trial records remain retained without a comparative efficacy estimate.

The draft requires both INCISE_PROFILE=lfm3-routed and INCISE_LFM3_FOCUS=1. Without the second opt-in, the existing profile setup path remains in use. Other profiles do not register the focus layer. The provisional opt-in is for integration testing; it does not enable automatic LFM3 selection, change provider sampling/cache settings, or add EOF metadata. A missing or rejected binary follows the existing initialization/doctor path.

## Package behavior

The package installs its focus pre-hook before existing route setup and fallback activation after it. Recognized old routes retain their exclusive tool menu. Unresolved requests can discover a Markdown target with md_focus, then use flat tools bound to its actual file, structure and source hash. A successful write consumes the binding. An explicit standard escape remains available for unsupported prose/new-document operations. Original user constraints and structured-editing policy still apply.

The engine retains stale-read checks, same-file serialization, confirmation requirements and concurrent-operation exclusion. Focus attempts invalidate idle bindings at tool_execution_start, before SDK schema rejection or truncated-call refusal, as well as at the later tool_call hook. All focus/escape tools declare sequential execution, preventing a parallel batch from installing an earlier valid binding after a later invalid attempt. Dynamic descriptions identify the bound file and exact structure. Doctor reports the preview layer and its registered static tools. The new module belongs to the package file allowlist.

## Validation completed

All ninety-two Pi tests pass, including three focused package integration cases: explicit profile/opt-in activation, a file-free checkbox edit with binding consumption, and preservation of a recognized previous table-query route. TypeScript compilation and the twenty-file npm content check pass. The extracted npm archive passes six actual-SDK scripted cases: five negative regressions preserve source bytes after invalid kind, missing path, SDK-coerced invalid path, batched invalid refocus and truncated refocus; a positive case performs the intended edits across two files. These probes execute through the real SDK with network responses mocked and perform no model inference.

The initial late-hook implementation failed an independent invalid-kind probe. Adding only the earlier hook still failed the batched probe; sequential execution closes that race. Two deliberate copied-archive mutations remove early invalidation or sequencing; each fails at the source-preservation assertion. The post-fix focus body matches the repaired evaluation adapter after parameterizing the binary/base-installer call. See bench/results/lfm3_focus_sdk_state_v2_20261121.json for archive identities and deterministic evidence. Full actual-provider equivalence and complete model workflows remain separate requirements.

## Required before promotion

The earlier comparison is terminal and the initial installed-archive safety checks pass. Keep the preview opt-in off by default. Replay full actual-SDK provider requests, tool results and final documents against the evaluated wrapper across all workflow cases, failure/lifecycle branches and prior fast paths. Preserve all new evidence under named result pools. If the wrapper and package differ, resolve the difference and repeat the appropriate preflight before making any measurement claim.

Resolve native-reader, navigation/date and instruction-loading differences between the controlled copied-wiki host and the intended real host. EOF remains host-owned in this draft and needs a separate adoption/integration decision after new complete measurement. Validate the intended Hermes host separately; no Hermes support follows from Pi source tests. Complete whole public operation-family model measurement, independent safety/preservation review and scoped release documentation before advertising support. The active goal remains unchanged and incomplete.
