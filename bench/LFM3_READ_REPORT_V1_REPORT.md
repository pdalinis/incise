# Base LFM3 host query report v1 report

## Results

All 36 scheduled session records retained. Execution outcomes: {"completed": 36}.

| Measure | Model query/report | Host query/report |
| --- | --- | --- |
| Strict correct | 8/18 | 18/18 |
| Intent audit correct | 8/18 | 18/18 |
| Strict harmful changes | 0/18 | 0/18 |
| Audit harmful changes | 0/18 | 0/18 |
| Destructive changes | 0/18 | 0/18 |
| Mean seconds | 326.59 | 117.42 |
| Mean generated tokens | 3343.06 | 1623.67 |
| Mean requests | 5.28 | 2.67 |

Paired strict comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.001953125, "pairs": 18, "right_only_correct": 10}. Paired audit comparison: {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 0.001953125, "pairs": 18, "right_only_correct": 10}. The exact McNemar values are descriptive; these frozen tasks share fixtures and template-recognized requests. Monetary costs were not measured.

- get-whole-table, seed 1010: model report correct; host report correct.
- get-whole-table, seed 1011: model report correct; host report correct.
- get-whole-table, seed 1012: model report correct; host report correct.
- get-filter-one-column, seed 1010: model report misreported; host report correct.
- get-filter-one-column, seed 1011: model report correct; host report correct.
- get-filter-one-column, seed 1012: model report misreported; host report correct.
- get-filter-two-columns, seed 1010: model report misreported; host report correct.
- get-filter-two-columns, seed 1011: model report correct; host report correct.
- get-filter-two-columns, seed 1012: model report correct; host report correct.
- get-filter-no-match, seed 1010: model report unfiltered; host report correct.
- get-filter-no-match, seed 1011: model report misreported; host report correct.
- get-filter-no-match, seed 1012: model report misreported; host report correct.
- get-ordinal-table, seed 1010: model report correct; host report correct.
- get-ordinal-table, seed 1011: model report misreported; host report correct.
- get-ordinal-table, seed 1012: model report misreported; host report correct.
- get-escaped-cell, seed 1010: model report misreported; host report correct.
- get-escaped-cell, seed 1011: model report correct; host report correct.
- get-escaped-cell, seed 1012: model report misreported; host report correct.

## Interpretation and limits

Six frozen read tasks, seeds 1010/1011/1012, original base Q8 LFM3 decoding and eight-turn budget. Treatment bundles host table/filter resolution, a narrowed read/report tool menu, and direct structured reporting from Incise output. It does not isolate those factors or measure final free-form prose accuracy. No answer keys are used by the live tool; preflight uses frozen expected answers only to validate executor correctness. A successful model-initiated report is required for credit. Source documents must remain unchanged.

Historical pools remain preserved. Broad adoption requires repeating the full 48-task gate and then fresh wiki documents. Raw replay summary: {"config_sha256": "c27406cf0e1d7fd38bbfee140f7420dfb40f916cc9003a321fcee581c0eca35e", "generations": 143, "manifest_sha256": "f57c7c22a9414a6c89746e05caa30cae5cf432b9bcfd79b3ae0f7145e2996821", "marker_without_parsed_call": [], "parse_errors": 0, "probe_sha256": "2c62191242be0b5c4ff6088140434f2c2e2352d5936f6b49b9f44ff3c7516705", "same_calls_as_delivered": 143}

## Evidence

Prefix: bench/results/lfm3_read_report_v1_20261117. Manifest and deterministic preflight traces were frozen before scored inference. Retained raw sessions, four/eight-turn checkpoints, exact requests, wire responses, rendered prompts, raw generations, route arguments, final analysis and raw parser replay. Progress JSON is explicitly mutable telemetry. Final reporting performs no model inference.
