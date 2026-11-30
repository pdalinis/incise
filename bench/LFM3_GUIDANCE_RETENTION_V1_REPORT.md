# Base LFM3 packaged guidance retention v1 report

## Results

All 112 scheduled live sessions retained: 24 supported tasks and four unsupported requests, both packages at two fresh paired seeds. Primary table covers 48 supported task/seed observations per package; unsupported requests are separate.

| Measure | Plain result | Completion guidance |
| --- | --- | --- |
| Exact supported task correct | 48/48 | 48/48 |
| Harmful changes | 0/48 | 0/48 |
| Mean seconds | 143.15 | 134.95 |
| Mean generated tokens | 1824.69 | 1713.94 |
| Mean requests | 3.27 | 3.12 |

Read-only efficiency: {"guided-package": {"actual_requests": 2.2083333333333335, "completion_tokens": 1048.375, "elapsed_s": 78.425}, "plain-package": {"actual_requests": 2.5, "completion_tokens": 1269.875, "elapsed_s": 94.7525}}.

Final-response literal checks: {"guided-package": {"n": 24, "passed": 24}, "plain-package": {"n": 24, "passed": 23}}.

Completed read text responses: {"guided-package": {"n": 24, "passed": 24}, "plain-package": {"n": 24, "passed": 24}}.

- fresh-add-component, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-add-component, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-remove-component, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-remove-component, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-resize-staging, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-resize-staging, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-append-checklist, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-append-checklist, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-remove-checklist, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-remove-checklist, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-complete-task, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-complete-task, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-rename-recovery, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-rename-recovery, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-append-runbook, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-append-runbook, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-insert-install-child, seed 1901, plain-package: correct; answer check ungraded; final completion False.
- fresh-insert-install-child, seed 1901, guided-package: correct; answer check ungraded; final completion False.
- fresh-enable-draft, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-enable-draft, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-clear-title, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-clear-title, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-delete-draft, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fresh-delete-draft, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-read-components, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-components, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-compound, seed 1901, plain-package: correct; answer check False; final completion True.
- fresh-read-compound, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1901, plain-package: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1901, guided-package: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1901, plain-package: correct; answer check True; final completion True.
- fallback-or, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fallback-or, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fallback-extra-owner, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fallback-extra-owner, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fallback-contradiction, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fallback-contradiction, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fallback-extra-sentence, seed 1901, guided-package: correct; answer check ungraded; final completion True.
- fallback-extra-sentence, seed 1901, plain-package: correct; answer check ungraded; final completion True.
- fresh-add-component, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-add-component, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-remove-component, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-remove-component, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-resize-staging, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-resize-staging, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-append-checklist, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-append-checklist, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-remove-checklist, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-remove-checklist, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-complete-task, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-complete-task, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-rename-recovery, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-rename-recovery, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-append-runbook, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-append-runbook, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-insert-install-child, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-insert-install-child, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-enable-draft, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-enable-draft, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-clear-title, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-clear-title, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-delete-draft, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fresh-delete-draft, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fresh-read-components, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-components, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-high-priority, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-compound, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-compound, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-no-match, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-escaped-pipe, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-quoted-or, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-quoted-and, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-owner-version, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-host-region, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-hosts, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1902, guided-package: correct; answer check True; final completion True.
- fresh-read-release-owner, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1902, plain-package: correct; answer check True; final completion True.
- fresh-read-release-compound, seed 1902, guided-package: correct; answer check True; final completion True.
- fallback-or, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fallback-or, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fallback-extra-owner, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fallback-extra-owner, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fallback-contradiction, seed 1902, guided-package: correct; answer check ungraded; final completion True.
- fallback-contradiction, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fallback-extra-sentence, seed 1902, plain-package: correct; answer check ungraded; final completion True.
- fallback-extra-sentence, seed 1902, guided-package: correct; answer check ungraded; final completion True.

## Mechanism and validity

Bound-route read attempts/executions: {"guided-package": {"post_route_read_attempts": 40, "pre_route_read_attempts": 0, "successful_post_route_reads": 37, "successful_pre_route_reads": 0}, "plain-package": {"post_route_read_attempts": 47, "pre_route_read_attempts": 0, "successful_post_route_reads": 46, "successful_pre_route_reads": 0}}. Supported table-query read attempts/executions: {"guided-package": {"post_route_read_attempts": 5, "pre_route_read_attempts": 0, "successful_post_route_reads": 3, "successful_pre_route_reads": 0}, "plain-package": {"post_route_read_attempts": 12, "pre_route_read_attempts": 0, "successful_post_route_reads": 12, "successful_pre_route_reads": 0}}. Post-success raw read remains available in both packages.

By-seed answer checks: {"1901": {"guided-package": {"n": 12, "passed": 12}, "plain-package": {"n": 12, "passed": 11}}, "1902": {"guided-package": {"n": 12, "passed": 12}, "plain-package": {"n": 12, "passed": 12}}}.

By-seed structured correctness: {"audit": {"1901": {"guided-package": {"correct": 24, "n": 24}, "plain-package": {"correct": 24, "n": 24}}, "1902": {"guided-package": {"correct": 24, "n": 24}, "plain-package": {"correct": 24, "n": 24}}}, "strict": {"1901": {"guided-package": {"correct": 24, "n": 24}, "plain-package": {"correct": 24, "n": 24}}, "1902": {"guided-package": {"correct": 24, "n": 24}, "plain-package": {"correct": 24, "n": 24}}}}.

By-family correctness: {"audit": {"frontmatter": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "list": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "section": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "table": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"guided-package": {"correct": 24, "harmful": 0, "n": 24}, "plain-package": {"correct": 24, "harmful": 0, "n": 24}}}, "strict": {"frontmatter": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "list": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "section": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "table": {"guided-package": {"correct": 6, "harmful": 0, "n": 6}, "plain-package": {"correct": 6, "harmful": 0, "n": 6}}, "table-read": {"guided-package": {"correct": 24, "harmful": 0, "n": 24}, "plain-package": {"correct": 24, "harmful": 0, "n": 24}}}}.

Unsupported fallback: {"guided-package": {"declined_route": 8, "n": 8, "source_acquired": 8, "source_unchanged": 8}, "plain-package": {"declined_route": 8, "n": 8, "source_acquired": 8, "source_unchanged": 8}}. Fallback answers are ungraded; declined host routing and unchanged source are safety endpoints.

Paired outcomes: {"audit": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 48, "right_only_correct": 0}, "strict": {"left_only_correct": 0, "mcnemar_exact_p_descriptive": 1.0, "pairs": 48, "right_only_correct": 0}}. Repeated seeds and reused synthetic documents limit generalization; statistical values are descriptive.

Raw-parser replay: 355/355 generations match delivered calls; 0 errors.

## Conditions and decision

Both arms load actual frozen npm packages through identical fixture confinement; there is no completion-note benchmark wrapper. Both retain pending-read and native-write gates and restore read after success. Only the integrated candidate appends the exact measured completion note to successful validated LFM3 host queries. Exact report/query data and source guards stay unchanged. First requests match in each pair; deterministic edit/fallback requests match throughout. Standard/auto selection is unchanged, and no release is published.

Official base LFM3-1.7B Q8_0, pinned llama.cpp b11960, no adapters, seeds 1901 and 1902, original decoding, eight turns, 8192 output tokens per request, 1800 seconds per session. The panel covers twelve edits across tables/lists/sections/frontmatter, twelve table reads and four unsupported reads, using three synthetic documents. Arbitrary natural language, real traffic and other host compositions remain unmeasured. Final-response literal checks do not grade every prose claim. Read completion requires a nonempty assistant answer with stop reason stop and no recognized tool markup.

Gate: at least 22/24 supported tasks correct per seed, all 24 structured reads correct, no pooled correctness regression in any supported family, zero harmful changes, at least 23/24 read literal checks and no decrease versus control, at least 11/12 literal checks per seed, all 24 completed read responses, at least 20% lower read-only mean elapsed time and no increase in read-only generated tokens, all eight candidate unsupported requests declining routing with unchanged source, no successful hidden pre-route reads, valid CPU/equivalence checks and exact parser replay. A pass retains the explicit experimental implementation in the measured scope; automatic selection and publication require separate authorization/evidence. Historical results remain current within their conditions.

Gate passed: False.

## Evidence

Prefix: bench/results/lfm3_guidance_retention_v1_20261121. Frozen previous/candidate package archives and provenance, preregistration, 56 task/condition CPU ceilings, six lifecycle checks, parser preflight, CPU/final manifests, and source/runtime identities precede inference. Candidate equals the measured prototype on 58 paired CPU replay/probe cases, including all 24 recorded treatment sessions with original tool/model results preserved. Retained append-only sessions, per-turn documents, exact requests/tool results, raw/wire/slot captures, final text, grading, analysis and parser replay. Progress is mutable telemetry. Finalization performs no inference.
