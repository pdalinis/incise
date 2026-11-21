# LFM3 focus SDK state v1 report

## Finding

An independent scripted public-fixture probe found that an invalid md_focus call could leave the previous selection writable. The actual Pi SDK validates arguments before emitting tool_call. The original refocus guard therefore never ran on a schema rejection. After a valid list focus and an invalid-kind refocus, the old checkbox tool still succeeded and changed the public fixture. The same sequence reproduced in the frozen copied-wiki host at 33dc47e8. No model inference or private document was involved in this probe.

Direct engine tests had covered invalid input, but they did not exercise the earlier SDK validation boundary. The new regression runs through the actual SDK and checks both the following tool menu and the final source bytes.

## Repair and validation

The repaired adapter invalidates an idle selection at tool_execution_start, which occurs before SDK schema validation and before a truncated-call refusal, and retains the later tool_call guard. Focus, focused action and standard-escape tools declare sequential execution. An earlier-hook-only prototype still failed when a batch contained a valid focus followed by an invalid one: parallel preparation rejected the second call before the first installed its binding. Sequential execution prevents that ordering. Busy-operation exclusion and the engine’s file/hash/confirmation guards remain in force. The SDK awaits event listeners in subscription order, so an earlier asynchronous listener does not bypass this guard.

An isolated Pi package draft exposes the layer only with the explicit LFM3 profile and a separate preview opt-in. Its extracted npm archive passes six actual-SDK public-fixture cases: five negative cases cover invalid kind, missing path, SDK-coerced invalid path, batched invalid refocus and truncated refocus; a positive case performs the intended edits across two files. All ninety-two Pi tests, type checking and the twenty-file package content check pass there. Two copied-archive mutations independently remove early invalidation or sequencing; both are caught at the source-preservation assertion. Main copied-wiki SDK tests also cover schema rejection and the existing path/confinement cases. Full package equivalence and complete model workflows remain required before adoption.

## Subsequent package equivalence

After the safety repair, a new forty-session actual-SDK teacher panel compared the extracted archive with the repaired wrapper across all twenty original wiki workflows. All provider request bytes, tool results and complete final file maps matched. The public aggregate commitment is results/lfm3_focus_package_equivalence_v1_20261121.json. This narrows the earlier package-equivalence requirement to untested host/failure/lifecycle branches; it establishes no model efficacy. The preview was then brought onto the working branch with both explicit opt-ins required and automatic selection disabled. Bounded navigation receives a separate new plan and candidate; these package-equivalence records are not its live controls.

## Effect on the wiki study

The EOF v1 comparison was administratively stopped at the next completed-trial boundary after the independent safety preflight failed. Nine completed trials are retained, no in-flight model trial was interrupted, the dedicated slot is idle and the live wiki hashes remain unchanged. The safety stop was outside the preregistered stopping rule and is disclosed as a deviation. No live answers were opened to make that decision, and the incomplete pool yields no comparative efficacy estimate or release pass. All thirty-nine captured generations reproduce their delivered calls in parser replay. See `results/lfm3_wiki_eof_v1_20261121_administrative_stop.json`.

The repaired package needs a newly named full original-population study with unchanged prompts/references and fixed gates. Earlier narrow-route, query-guidance and cache-control claims retain their original scopes; they are not whole-wiki results. Generic focus remains unverified for release. Benchmark impact: composition-wide live remeasurement remains required for the generic focus profile; these deterministic tests establish executor state behavior only.

## Latency follow-up

A combined transport-only check of the closed pool confirmed first-request-cold/within-session-cache flags on all thirty-nine provider requests. It also found substantial remaining prompt-processing work. At least one session read roughly 28 KB of navigation index text before opening its much smaller target document. This motivates a separately preregistered bounded-navigation comparison. It establishes no navigation speedup, treatment benefit or answer score. EOF metadata remains unverified; do not adopt it from the stopped pool.
