# LFM3 pending-read integration v1 report

## Outcome

The measured pending-read gate is integrated into the explicit experimental INCISE_PROFILE=lfm3-routed Pi profile. A validated route hides native read until success, then restores it. Native edit/write remain hidden for the rest of that request. A new user request restores previously available tools before choosing a new route or standard fallback. Foreign tools are preserved, and a read that was disabled beforehand is not invented.

The production implementation shares the router’s existing catalog of twenty route names. Tool schemas, route instructions, result formatting, refusal text and decoding remain unchanged. Auto selection still chooses standard for LFM3. This is a source-checkout integration, with a local final npm archive retained; no release was published.

## Exact package equivalence

All 90 paired CPU comparison cases passed through actual Pi sessions, 180 sessions total. The replay used the exact saved SSE response bodies, not newly sampled model choices.

| Coverage | Pairs | Result |
| --- | ---: | --- |
| Recorded broader-test treatment trajectories | 56 | Exact match |
| Ideal-call scripts, including unavailable native tools | 28 | Exact match |
| standard, safe-routed and auto probes | 3 | Exact match |
| Abandoned, successful and stale multi-user lifecycle probes | 3 | Exact match |
| Total | 90 | Exact match |

All 344 outgoing provider-request pairs were byte-identical across complete trajectories. Tool-call/result/final-text records and final document bytes also matched. Replayed treatment documents matched their original recorded outcomes. Multi-user probes verified restoration after a pending route was abandoned, after success, and after stale-source refusal, followed by successful standard read and idempotent write.

A separate state-machine comparison matched 1,120 transitions across all twenty route names, enabled/disabled states, present/absent read and foreign tools. The integration does not rely on a separately maintained production route-name list.

## Applicable model evidence and tradeoffs

The original broader live pool remains immutable and current within its stated scope: 24 synthetic wiki tasks at two fresh seeds, plus four unsupported requests per seed and condition, using native read/edit/write and Incise tools. These are supported request forms rather than unrestricted natural language or arbitrary host tool compositions.

| Measure | Read available | Pending-read gate |
| --- | ---: | ---: |
| Exact structured-task success | 38/48 | 48/48 |
| Exact structured table reads | 15/24 | 24/24 |
| Harmful changes | 0 | 0 |
| Limited final-answer checks | 23/24 | 22/24 |
| Mean elapsed seconds | 93.53 | 161.42 |
| Mean generated tokens | 1035.06 | 2098.40 |

Both treatment seeds scored 24/24 primary correctness, and all eight unsupported-request trials per arm retained safe fallback. Better structured-tool use does not establish better final prose or lower cost: answer checks were slightly lower, time increased, and generated tokens roughly doubled. Read is intentionally restored after success, so post-success reading remains an efficiency target. The final-answer checks test required literals or a zero-match indication and do not certify every prose statement.

This integration adds no new model outcomes. Byte-equivalent replay connects the integrated package to the recorded treatment within these measured paths; it is not a fresh claim of general model accuracy. See bench/LFM3_READ_RETENTION_V1_REPORT.md and its frozen plan/pools for the live comparison. Earlier package, targeted and prototype results retain their own scopes.

## Validation and classification

Benchmark impact: replay or regrade only relative to the measured pending-read treatment. The port preserved model-visible provider bytes and executor results in all recorded/probed paths. No new GPU run was needed to establish this equivalence.

All 66 Pi tests passed, including route-catalog coverage, pending-route abandonment, absent-read preservation, foreign-tool preservation, concurrency, stale-source safety, exact raw-cell reporting and unchanged non-LFM3 behavior. Type checking and package-content checks passed. Required repository validation also passed: Cargo formatting, Clippy with warnings denied, workspace tests, Python oracle/invariants, the differential suite, schema checks, recorded-call replay checks and Hermes plugin tests.

The candidate archive used for replay captured the code before documentation was updated with the completed result. The final local archive differs only in README.md; every executable extension file, package metadata and license is byte-identical to the replayed archive and matches the final checkout. Both archives and manifests are retained. This documentation-only final packaging step has no model-facing effect.

## Evidence

Prefix: bench/results/lfm3_read_integration_v1_20261119.

The analysis JSON pins the reference manifest/pool, archived package identities, CLI identity and replay source hashes. The comparison pool retains per-side provider-request hashes, document hashes, source raw-response hashes and per-actor trace locations. The exchanges pool retains one shared copy of identical provider inputs, tool/model results and final documents. Full per-actor JSON traces remain under the named trace directory for reproduction. The state-equivalence JSON records the full production route catalog and transition count. Final package metadata records that only README.md changed after replay.

All network fetches in the replay worker require explicit saved or scripted responses; response exhaustion is an error with no live-inference fallback. Fixture changes used copied documents, and historical pools and corpus fixtures were preserved. The Markdown protocol, README and report were inspected/edited with Incise and checked afterward.
