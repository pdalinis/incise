# Grounded-plan and consensus profiles for Pi: findings

Dated 6 December 2026. Scope: Gemma 4 26B-A4B (`gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf`, llama.cpp `b12770-21d37994c`, thinking off) through Pi, headless, single Markdown file per request.

## Benchmark-impact classification

Composition-level, opt-in. `INCISE_PROFILE=plan` and `INCISE_PROFILE=consensus` add new model-facing tools, tool descriptions, a planner prompt and a host-driven tool loop. Neither is selected by `auto`. The bytes visible to the model and the executor behavior of `standard`, `safe-routed`, `safe-small` and `minicpm-list` are unchanged; the only shared change is the text of the unknown-`INCISE_PROFILE` error. No earlier measurement is superseded.

## Chronology

All three confirmatory runs used fresh cohorts written by a separate agent without access to model outcomes or the profile designs, sealed before the preregistration, and scored by exact final-document SHA-256.

| Run | Preregistration | Cohort | Arm | Result | Decision |
| --- | --- | --- | --- | --- | --- |
| Plan v1 | [PLAN_CONFIRM_V1](PLAN_CONFIRM_V1.md) | 66 cases, workshop | `plan` | 116/132 (87.9%), 9 incorrect documents | not supported |
| | | | `standard` | 100/132 (75.8%), 17 incorrect documents | comparator |
| Plan v2 | [PLAN_CONFIRM_V2](PLAN_CONFIRM_V2.md) | 90 cases, robotics | `plan` | 151/180 (83.9%), 24 incorrect documents | not supported |
| | | | `standard` | 144/180 (80.0%), 16 incorrect documents | comparator |
| Consensus v1 | [CONSENSUS_CONFIRM_V1](CONSENSUS_CONFIRM_V1.md) | 90 cases, veterinary clinic | `consensus` | 0 incorrect documents saved; 99/144 edit trials saved automatically, all correct | supported |

Results: [`results/plan_confirm_v1_20261205/`](results/plan_confirm_v1_20261205/), [`results/plan_confirm_v2_20261205/`](results/plan_confirm_v2_20261205/), [`results/consensus_confirm_v1_20261206/`](results/consensus_confirm_v1_20261206/).

## What was learned

- Grammar-grounded addresses remove invented targets, but not wrong choices. Development scores on exposed cases did not transfer: plan v2 scored 93.9% on the exposed v1 cohort and 83.9% on fresh content.
- Llama.cpp's Gemma 4 tool-call path enforced enum values but not `anyOf` structure in tool arguments; `response_format` enforced the full schema, so the planner runs as a host-side `response_format` request.
- A same-model review of the planned diff lowered strict pass on the exposed v1 cohort (93.9% without, 81.1% with) through false objections and missed the unrequested steps it targeted. It is opt-in (`INCISE_PLAN_REVIEW=1`) and not measured further.
- Errors of the plan and standard methods were largely different. Offline on the two plan cohorts, saving only byte-identical results of the two methods would have saved 167 of 252 edit trials with one incorrect document; a tie-break by a second sample of the same method saved 12. The consensus profile was built on that observation and then tested on the fresh third cohort.

## Consensus v1 detail

180 valid trials, no transport errors. Edit-case trials: 99 saved automatically (precision 100%, Wilson 95% interval 96.3–100%; coverage 68.8%, 60.8–75.8%), 40 escalated with candidates (37 included the expected bytes), 5 saved nothing. Four of those five were HTTP 500 responses when the host-driven tool method's output ran away inside a tool call and the server could not parse it; the request then failed with nothing saved. Policy cases passed 33/36; the misses were two read-only table questions and one conditional report whose replies lacked an expected answer term. Mean 18.2 seconds per trial.

Automatic coverage by family: lists 26/28, sections 23/36, tables 18/28, multi-step 18/28, frontmatter 14/24.

## Comparison with the recommended Gemma auto profile

Preregistered in [CONSENSUS_VS_AUTO_V1](CONSENSUS_VS_AUTO_V1.md); results in [`results/consensus_vs_auto_v1_20261206/`](results/consensus_vs_auto_v1_20261206/). Same 90 cases, seeds, conditions and scoring as the consensus run; `auto` used the measured Gemma gate's 20-tool allowlist.

| Profile | Incorrect documents saved | Correct edits saved without asking (of 144) | Strict pass (of 180) | Mean seconds |
| --- | --- | --- | --- | --- |
| `consensus` | 0 | 99 | 132 (73.3%) | 18.2 |
| `auto` (`safe-routed`) | 46 | 103 | 126 (70.0%) | 34.5 |

Paired strict pass did not differ significantly (28 consensus-only, 22 auto-only, McNemar p = 0.48). The difference is in harm: by family, `auto` saved incorrect documents in frontmatter (18), policy (7), sections (6), multi-step (5), lists (4), table reads (4) and tables (2). Inspected sessions show requests outside its routes falling back to the general tools, which then edited while answering read-only questions, wrote frontmatter requests as section text while reporting the key as updated, and retried destructive edits. The older 479-trial `auto` result used a different task set on which its routes were developed; this cohort was new to both profiles.

## Changes after the measurement

Commit `980c0e36b` changed failure handling after the run: a method that fails now contributes no candidate (the other method's change is offered, not saved), and the tool method's output cap fell from 2048 to 1024 tokens. Automatic saves still require byte-identical results from two methods, so it cannot add an incorrect automatic save, but it can change coverage. The measured coverage applies to `919985544`, not to later code.

## Limits

- One model, one runtime, headless Pi SDK sessions, single-file requests, synthetic cohorts in the style of the earlier knowledge-base tasks.
- Gemma's recommended `auto` (`safe-routed`) profile was compared on the v3 cohort only, with an 8-turn cap where its original gate used 4.
- The interactive choice dialog and `/incise-undo` are covered by unit tests only.
- About a third of edit requests need the user to choose. Raising coverage, for example with a third independent method, needs its own preregistered measurement.
