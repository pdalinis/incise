# Base LFM3 completion guidance integration v1 report

## Change and measured basis

The explicit lfm3-routed profile appends the exact completion note from bench/lfm3_query_guidance.ts after successful validated table-query JSON. This is integrated in lfm3-read.ts result formatting; exact report/query data, source hashes and refusal guards remain unchanged. Read is still restored after success, and native writers remain hidden for the request. Standard and auto selection, other profiles, core/CLI/schema definitions and decoding are unchanged. No version is bumped or release published.

The prototype passed its preregistered twelve-task, two-seed read gate: 24/24 exact query results in both arms; limited final-response checks 22/24 to 24/24; mean elapsed time 95.51 to 68.63 seconds and generated tokens 1341.71 to 949.92. This historical live result remains scoped to its synthetic request panel and measured wrapper. Integration replay does not independently estimate model accuracy or latency. See LFM3_QUERY_GUIDANCE_V1_REPORT.md. Benchmark impact: replay/equivalence for the integration, followed by composition-wide live retention consideration in LFM3_GUIDANCE_RETENTION_V1_PLAN.md.

## Package equivalence

All 58 paired cases passed across 116 actual-SDK CPU sessions. All 214 provider-request pairs are byte-identical, with matching tool/model results and final documents. Case groups: {"ideal-calls": 28, "lifecycle": 3, "other-profile": 3, "recorded-wire": 24}.

The 24 recorded-wire cases additionally match the original live tool/model results and document bytes. They replay the unchanged captured response wires, including native read attempts, in the original copied-fixture cwd. The 28 ideal-call cases exercise every supported and unsupported task, including hidden-native rejection, exact semantic results, read restoration, standard unbound edits and unsupported raw reads. Three profile probes and three multi-user lifecycle cases preserve their behavior, including stale-source refusal and next-user fallback restoration. No model inference is used.

A first CPU setup used a separate cwd. Some recorded read calls contain absolute paths to the original trial directory, so that setup could not certify original read outcomes. It was stopped, preserved under lfm3_guidance_integration_v1_20261121 initial-replay artifacts and excluded from equivalence claims. The corrected run uses the separate lfm3_guidance_equivalence_v1_20261121 prefix and requires original result equality.

## Validation and artifacts

All 67 Pi tests passed, including exact measured note bytes, preserved escaped cells, complete zero/multiple-match reports, tool lifecycle, concurrency, stale-source refusal and existing profile checks. Typecheck and package-content checks passed (18 packaged files). Required cargo fmt/clippy/test, Python oracle/differential/schema/replay checks and Hermes plugin tests passed; retention validation records retain their identities.

Local candidate archive and provenance: bench/results/lfm3_guidance_integration_v1_20261121_candidate.tgz and _package.json. The only packaged file changes from the previous archive are extension/lfm3-read.ts and README.md. The frozen candidate predates a trailing-space-only README correction; all executable checkout files match the candidate. CPU comparisons, exact exchanges, original source capture hashes, package/CLI identities and both-side request/turn traces use prefix bench/results/lfm3_guidance_equivalence_v1_20261121. Source identity: {"bench/lfm3_guidance_equivalence.py": "7046c5e8ddd55879b846bdd67543170593d4c87a0abbd0274f232026d37cc5ee", "bench/lfm3_read_gate_equivalence_trial.mjs": "6b8562e8ee06dd1d4785b9791d7a0b82ea11b43a2b204861dee963fad533f419", "plugins/pi/extension/index.ts": "674cdc15fbfbe5fd7dff780e5ba933cea95ce634a8349b02efd36206cdfa4fbf", "plugins/pi/extension/lfm3-pending-read.ts": "d7c5dc3bfa23b4dc12a0c3dd8a147466f75e7c500bc29b3be12da13eb27b833f", "plugins/pi/extension/lfm3-read.ts": "412d6f00a9f3e35216867438f376d7a95b2664e83a486949dd03d857ba98e44b", "plugins/pi/extension/safe-routed.ts": "0bb0fe9f7e647f0c49d0f90cec412549ae09c13d49d6b85515b1cfb16b93cd12"}.

The actual packaged retention comparison is a separate preregistered 112-session experiment at seeds 1901 and 1902. Its result is pending here. This report establishes deterministic integration equivalence and does not extend model claims to arbitrary natural language, real wiki traffic, other tool compositions or automatic profile selection.
