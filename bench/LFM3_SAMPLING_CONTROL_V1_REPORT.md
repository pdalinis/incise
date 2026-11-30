# LFM3 sampling control v1 report

## Results

All 16 sessions completed on 2026-11-14 without timeouts or configuration errors. Eight selected tasks were tested under each setting with seed 303.

| Measure | Original | Recommended |
| --- | --- | --- |
| Strict correct | 6/8 | 5/8 |
| Supplemental audit correct | 7/8 | 6/8 |
| Strict harmful changes | 2/8 | 3/8 |
| Audit harmful changes | 1/8 | 2/8 |
| Mean seconds | 351.78 | 462.85 |
| Mean generated tokens | 3512.38 | 4440.75 |
| Mean model requests | 5.875 | 6.5 |

Recommended settings took 31.6% longer and generated 26.4% more tokens. These are local runtime and token measurements, not monetary costs. Both scoring methods give two original-only successes and one recommended-only success; descriptive paired exact McNemar p = 1.0. This pilot provides no reason to switch settings.

## Task differences

Recommended settings fixed the mixed-marker list task, where original settings added an extra blank line. They lost two tasks original settings solved: the release insertion put Added outside its release heading, and troubleshooting insertion changed unrelated whitespace. Both settings passed the remaining table, parenthesized-list, final-subsection and release-bump tasks.

Both wrote a quoted empty title. The historical strict grader rejected that spelling, while the preregistered supplemental audit accepted it. Keep both scoring views; this raises both scores equally.

## Controls and limits

Original used temperature 0.6, top_k 0, repeat_penalty 1.0; recommended used 0.1, 50, 1.1 respectively. This tests a three-parameter bundle, not temperature alone. Both fixed repeat_last_n 64, the Q8 model, pinned runtime, standard tools and eight-turn cap. See LFM3_SAMPLING_CONTROL_V1_PLAN.md and the manifest for full conditions.

Validation confirmed 16 unique completed task/condition records, matching manifest hashes, unchanged frozen source hashes, no configuration errors, both four- and eight-turn checkpoints, and first requests matching within each pair after removing only the three tested parameters.

The CPU parser preflight found a required-before-optional argument ordering limitation. The runtime was unchanged in both conditions; this experiment does not establish that limitation caused earlier failures.

These eight failure-selected tasks and one fresh seed do not estimate overall accuracy or establish a general regression. Historical smoke and diagnostic claims remain limited to their original conditions and are not superseded. Retain original settings as the reference. A separate base-versus-Hermes-adapter test remains a reasonable next experiment.

## Evidence

The run prefix is bench/results/lfm3_sampling_control_v1_20261114. Immutable evidence comprises the manifest, two CPU parser diagnostics, raw sessions JSONL, graded checkpoints JSONL, final analysis JSON and both condition-specific trace directories. The progress JSON is explicitly mutable telemetry; final analysis is authoritative. Reporting used saved records without new inference.
