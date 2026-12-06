# Consensus vs recommended Gemma `auto` profile (preregistration)

Written and committed before any `auto` outcome on the cohort below was inspected.

## Question

On the same fresh cohort and conditions as [the consensus confirmatory run](CONSENSUS_CONFIRM_V1.md), how does Gemma 4 26B-A4B's recommended Pi setup (`INCISE_PROFILE=auto`, which selects `safe-routed` for Gemma) compare with `INCISE_PROFILE=consensus` on incorrect documents saved and on correct edits saved without asking the user?

The consensus results already exist (`results/consensus_confirm_v1_20261206/`). The `auto` profile was neither designed nor tuned on this cohort, so its outcomes are fresh.

## Cohort and conditions

- Cohort: `synthetic/plan-confirm-v3-20261206/cases.json` (SHA-256 `34bb72cf651d35b73cce601cf65fdfc716e6a59773668ef78828d6c31fd2d735`), all 90 cases, seeds 1 and 2.
- Arm `auto`: `INCISE_PROFILE=auto` with the 20-tool allowlist of the measured Gemma gate (`gemma_safe_routed_full_v8.py` `FULL_TOOLS`: the eight standard Incise tools plus twelve route tools). Raw `edit`, `write`, `read` and `bash` are not active, as in that gate.
- Everything else as in the consensus run: the same model, server, Pi SDK runner, thinking off, `maxTokens` 4096, at most 8 turns (the original gate used 4), prompt format, harness `plan_confirm_e2e_v1.py`, and SHA-256 scoring.

## Endpoints (descriptive; no pass/fail threshold)

For each profile on the same 180 (case, seed) pairs:

1. Incorrect documents saved: trials whose final bytes changed and differ from the expected bytes (any family).
2. Correct edits saved without asking: edit-case trials whose final bytes equal the expected bytes.
3. Strict pass under the shared rule, with Wilson 95% intervals, and paired discordance on (case, seed).

`auto` saves every edit it makes; consensus saves only agreed edits and returns the rest to the user, so endpoint 2 measures autonomy and endpoint 1 measures harm. Both are reported together; neither is reported alone. Transport failures are handled as in the consensus plan. Results go to `results/consensus_vs_auto_v1_20261206/`.
