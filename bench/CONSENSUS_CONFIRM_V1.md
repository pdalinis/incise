# Consensus profile confirmatory run v1 (preregistration)

Written and committed before any model outcome on the cohort below was inspected. The code under test is the repository state at the commit that adds this file.

## Question

With Gemma 4 26B-A4B, does `INCISE_PROFILE=consensus` save Markdown edits autonomously without ever saving an incorrect document, while still saving a useful share of requests on its own?

The profile gives the session model one `markdown_edit` tool. Two independent methods prepare the user's request on separate temporary copies: (A) the grounded edit plan from the plan profile, and (B) the standard Incise tools driven by the host in a tool-call loop of at most 8 turns. Byte-identical changes are saved automatically. Otherwise nothing is saved without the user: in an interactive session both diffs are shown for a choice; in this headless run the trial ends with both options and no save. An ask or answer from method A is returned without running method B.

## Background (exploratory, not evidence)

The plan-profile confirmatory runs v1 and v2 did not support their hypotheses. Offline, on the 252 edit trials of those two now-exposed cohorts, saving only when the plan and standard arms produced identical changed bytes would have saved 167 (66%) automatically with 166 correct; the one incorrect save (a doubly quoted string) is addressed by the plan profile's quote handling. Breaking ties with a second sample of the same method saved 12 incorrect documents, so agreement is only trusted across different methods. Method B here is a host-driven loop rather than the Pi session the standard arm used, so its behavior may differ.

## Cohort

`bench/synthetic/plan-confirm-v3-20261206/cases.json`, sealed in its own earlier commit before this plan was written and before any outcome on it existed. Its case count, family mix and SHA-256 values are stated in that commit and recorded again in `run-meta.json`. A separate agent wrote it without access to model outcomes, results directories, earlier cohorts' requests, or either profile's design. It was checked only for internal consistency. All cases are used; none may be added, removed or edited.

## Arm and conditions

- `consensus`: `INCISE_PROFILE=consensus`, active tool `markdown_edit` only, headless.
- Gemma 4 26B-A4B through the local llama.cpp server alias `gemma4-direct-q8`; Pi SDK via `bench/pi_trial.mjs`; thinking off; `maxTokens` 4096; at most 8 session turns; seeds 1 and 2; prompt ``In `<fixture path>`: <instruction>``. Server build, model path, launch command and sampling defaults are recorded before the first trial.
- Harness `bench/plan_confirm_e2e_v1.py --arms consensus`; summary `bench/consensus_confirm_summary_v1.py`. The harness refuses to start with uncommitted changes under `plugins/`, `bench/` or `crates/` (its own output under `bench/results/` excepted).

## Scoring

A trial's document is correct when its final SHA-256 equals the case's `expected_sha256`, or, for a case with no expected operations, when it is unchanged. Because the run is headless, every changed document is an automatic save. An incorrect document saved is any trial whose final bytes changed and are not the expected bytes, in any family. Coverage is the share of edit-case trials (cases with expected operations) whose document was saved.

## Endpoints and decision rule

Primary, over all valid trials (cases × 2 seeds):

1. zero incorrect documents saved, and
2. coverage at least 50% of edit-case trials.

Supported only if both hold and the run is valid; otherwise not supported, with no partial credit and no retrospective exclusion.

Secondary, reported regardless: automatic-save precision with a Wilson 95% interval; coverage interval; route counts; escalations, and how many offered a candidate equal to the expected bytes; edit trials that ended with no change and no escalation; policy-case pass under the earlier reply rule; per-family figures; mean seconds per trial.

## Validity, stopping and reporting

Every trial runs once; no early stopping and no code, prompt or server change during the run. A transport failure (worker crash, unparseable output, timeout, server unavailable) is recorded and not scored; it may be rerun once, recorded; more than 5% transport failures invalidates the run. Results go to `bench/results/consensus_confirm_v1_20261206/` and the decision is reported exactly as defined above, together with every incorrect save and every escalation.
