# LFM3 pending-read integration equivalence protocol

## Scope and classification

The broader pending-read retention run passed its preregistered gate at 48/48 exact structured tasks versus 38/48 control, with zero harm and safe unsupported fallback. Limited final-response checks were 22/24 versus 23/24 and average elapsed time increased from 94 to 161 seconds. Its supported forms, synthetic documents and host tool composition remain the evidence boundary.

Integrate the unchanged PendingReadGate behavior only into the explicit experimental lfm3-routed profile. Use the router’s existing tool-name catalog to avoid maintaining a separate production copy. Keep schemas, route instructions, result formatting, refusal messages, decoding and auto selection unchanged. Preserve read restoration after success, new-request restoration, and the absence of tools that were disabled before the request.

Benchmark impact: replay or regrade only relative to the measured treatment if deterministic package equivalence passes. This is a port of the measured interface, not a new model-facing candidate. Any provider-request, tool-result or document mismatch blocks the equivalence claim and must be preserved and diagnosed. Do not infer fresh model accuracy from CPU replay. No model inference, release publication or automatic routing change is authorized by this protocol.

## Frozen reference and candidate

Reference is the exact package archive and benchmark wrapper recorded in bench/results/lfm3_read_retention_v1_20261119_manifest.json. Candidate is a new actual npm archive from the integrated checkout, with archive and extracted-file hashes retained under bench/results/lfm3_read_integration_v1_20261119. The same Pi SDK, model descriptor, original user bytes and pinned CLI serve both sides.

Run the reference through the recorded pending-read wrapper and candidate through the ordinary fixture-confinement wrapper, without a second benchmark read gate. Reuse the original fixed copied-fixture cwd so absolute paths, native error text and returned path fields remain comparable. Reset only the marked sandbox between actors. Historical fixtures, source responses, manifests and result pools stay read-only.

## CPU-only comparison population

Compare 90 paired cases, 180 actual-Pi sessions. Replay all 56 treatment trajectories from the broader run using their exact saved HTTP SSE response bodies, preserving thought text, tool calls and final responses. No model chooses new calls. Also run 28 deterministic ideal-call scripts, one for every supported and unsupported task: validate native read/edit/write rejection before each bound route, one successful semantic call, restored raw read after success, standard unbound edits and raw-read fallback.

Three paired probes compare standard, safe-routed and auto on the same high-priority read with no model calls. Three paired multi-user lifecycle probes cover abandoning a pending route, completing a route, and a concurrent source change that refuses the query, each followed by an unsupported user request that successfully reads and performs an idempotent native write. Core and plugin unit tests cover the production route catalog, foreign tools, disabled reads, repeated/concurrent calls and stale-source safety.

The replay worker blocks every fetch that lacks an explicit saved SSE response or scripted response. Recorded-response exhaustion is an error; no live inference fallback exists. ModelRuntime network refresh remains disabled. The CLI may operate only on fixture copies. External lifecycle source changes use Incise and are checked.

## Acceptance and retained evidence

For every pair require byte-identical outgoing provider JSON across all turns, identical tool-call/result/final-text records, and byte-identical final documents. Replayed treatment documents must also equal their original recorded final documents. Validate native-tool refusal results and post-success reads in ideal scripts, stale-source refusal and next-user native restoration in lifecycle probes. Require identical provider inputs for the three other profiles. Stop on the first mismatch or worker/confinement failure, preserving partial traces and completed comparison rows.

Retain append-only comparison records and one shared copy of matching provider exchanges/results/documents, per-side request hashes, source raw-response hashes, frozen candidate archive/provenance, reference manifest/pool hashes, CLI/source hashes and checked report. Full local per-actor traces remain available for mismatches and reproduction. Replays use no GPU and establish interface equivalence over the recorded trajectories and probes, not arbitrary prompt correctness.

Run required repository checks plus Pi tests, type checking and package-content checks. If all comparisons pass, the broader live results remain applicable to the integrated interface within the same measured scope. Keep the latency and final-prose limitations in documentation. Experimental opt-in integration is complete only after this verification; auto remains standard for LFM3 and no release is published.
