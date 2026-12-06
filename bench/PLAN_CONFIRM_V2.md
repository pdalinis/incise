# Plan profile confirmatory run v2 (preregistration)

Written and committed before any model outcome on the cohort below was inspected. The code under test is the repository state at the commit that adds this file.

## Question

Does `INCISE_PROFILE=plan` (v2) edit Markdown correctly and safely with Gemma 4 26B-A4B on content its design never saw?

## What changed since v1, and why

The v1 confirmatory run (`bench/PLAN_CONFIRM_V1.md`, results in `bench/results/plan_confirm_v1_20261205/`) did not support the hypothesis: 116/132 (87.9%) with 9 incorrect documents. Its post-hoc failure analysis, and development runs on that now-exposed cohort, motivated these changes:

- Each table's rows and columns and each list's items are grammar variants of that target, so a row or item from another target cannot be addressed.
- A new heading must be one heading's text; section text may not contain heading lines; one layer of quotes around a frontmatter string is removed.
- An ask always ends with an explicit question.
- Plan verbs start with the kind of thing they change (`list_`, `table_`, `section_`, `field_`). This was meant to stop unrequested list removals that preceded table deletions; on the exposed cohort it made no measurable difference (124/132 either way; 7 vs 6 incorrect documents) and the unrequested list steps persisted, so the prefix-collision explanation is not supported. The names are kept as neutral.
- A same-model diff review was built and measured on the exposed cohort; it lowered strict pass (93.9% without, 81.1% with) and is disabled by default. It is not part of this test.
- One corrected plan is requested when a plan is refused before anything is saved; nothing is saved if the second plan is also refused.

Those development numbers come from an exposed cohort and are not evidence for this question. On that cohort v2 without review scored 124/132 (93.9%) with 6 to 7 incorrect documents, so the zero-incorrect-document criterion is not expected to be met; the run is made to measure v2 on fresh content under the fixed rule.

## Cohort

`bench/synthetic/plan-confirm-v2-20261205/cases.json`, sealed in its own earlier commit before this plan was written and before any outcome on it existed. It holds 90 cases (section 18, list 14, table 14, multi-step 14, policy 12, frontmatter 12, table-read 6) over `robotics.md` (SHA-256 `7c12c496096070b556b8dec660fb4fafe36371f74603340d7c07c7a4afc633aa`); `cases.json` has SHA-256 `1ba5ad27b8cbd3cb27c7616cafd177af48950fce62dd0b50ee9d1b60356afd2d`. A separate agent wrote it without access to model outcomes, results directories, the v1 cohort's requests, or the plan design. It was checked only for internal consistency: every expected operation applies through the oracle, every expected hash reproduces, and the scorer accepts each case's correct outcome.

All cases are used; none may be added, removed or edited.

## Arms, conditions and scoring

Identical to v1 (`bench/PLAN_CONFIRM_V1.md`), using the same harness `bench/plan_confirm_e2e_v1.py` and summary `bench/plan_confirm_summary_v1.py`:

- `plan`: `INCISE_PROFILE=plan`, active tool `markdown_plan` only, diff review off (the default).
- `standard`: `INCISE_PROFILE=standard` with `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, `table_get`, `md_tables`, `md_lists`, `md_outline`, `read`.
- Gemma 4 26B-A4B through the local llama.cpp server alias `gemma4-direct-q8`; Pi SDK via `bench/pi_trial.mjs`; thinking off; `maxTokens` 4096; at most 8 turns; seeds 1 and 2; prompt ``In `<fixture path>`: <instruction>``.
- Strict pass by final document SHA-256; policy cases require no change, a question mark when clarification or approval is expected, and every `answer_terms` entry in the final reply.

## Endpoints and decision rule

Primary, `plan` arm over all valid trials (90 cases × 2 seeds = 180):

1. strict pass rate at least 95%, and
2. zero incorrect changed documents.

Supported only if both hold and the run is valid; otherwise not supported, with no partial credit and no retrospective exclusion. Secondary endpoints, validity (at most 5% transport failures; one recorded rerun per transport failure), stopping (none) and reporting are as in v1. Results go to `bench/results/plan_confirm_v2_20261205/`.
