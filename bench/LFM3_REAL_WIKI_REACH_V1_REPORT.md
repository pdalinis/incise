# Base LFM3 real-wiki route reach v1

## Result

The current lfm3-routed profile has zero differential reach on twenty unchanged, authored requests drawn from a private real-document wiki candidate. All twenty fall back to the standard tool surface. Forty CPU-only SDK sessions produced equal provider requests in each pair, both initially and after scripted native/structural reads. No live model sessions were run. This is a coverage finding, not a zero-percent task-success score.

The planned paired GPU comparison is not launched: these requests never enter the LFM3-specific route. A standalone shared-condition reliability run could measure wiki task success later, but would not measure the routed profile's benefit. Aggregate evidence is in results/lfm3_real_wiki_reach_v1_20261121.json; the unfinished model protocol is LFM3_REAL_WIKI_PILOT_V1_DRAFT.md.

## Population and privacy

The candidate snapshot contains fifteen actual wiki documents. The twenty prompts comprise eight reads, eight edits and four ambiguity/constraint guards. Every case is authored-from-real-documents; none is replayed user traffic. Wording was hashed before route discovery and the hash still matches. Documents, task text, private rubrics, draft goldens and traces remain outside Git in owner-only directories. Only opaque commitments and aggregates are published.

The discovered wiki was used as a steerable working candidate while a source/provenance question remained unanswered. This is a focused candidate set, not a confirmed representative sample of the whole wiki. Grading oracles remain draft. Their unfinished state does not affect prompt-only route reach, but excludes this pack from live task-success collection. Selected source bytes were checked against the copies after probing and remain unchanged.

## Method and observed equality

First, bench/lfm3_package_discovery.mjs compiled the frozen candidate against all twenty prompts using its CPU discovery adapter: zero bound routes. Then bench/wiki_route_reach.py used actual Pi SDK 1.0.4 sessions in both profiles with the same package, binary, stable copied cwd, agent directory, prompt, seed and tool composition. Both arms exposed native read/edit/write and the eight standard Incise tools. Implicit context and skills were disabled. This composition does not yet include the full wiki navigation tools or instruction loader.

The existing bench/lfm3_read_gate_equivalence_trial.mjs worker replaced provider fetch with scripted responses before session construction. Each session performed a native index read, a structural outline read, and a scripted final response. No live provider or GPU was contacted. All twenty pairs had exactly equal first requests, all three requests, both tool results and active-tool histories. The copied documents were hashed after each session and remained byte-identical.

Equality is exact JSON payload equality, with no normalization of prompts, tool definitions or paths. Private per-pair request hashes are committed through one opaque rows digest. This is bounded exchange equality, not universal executor equivalence, model-generated navigation, final-answer quality, task completion or latency evidence. The helper refuses a bound route or a changed composition instead of treating its scripted reads as a general route evaluator.

## Why the optimization is unreachable

The mutation router first extracts a single explicit Markdown path from the original user prompt. The LFM3 read resolver likewise needs an explicit supported file/instruction form. None of the twenty natural wiki prompts contains such a path. File-free topic names therefore retain standard Incise, including the broader schemas that the routed profile was designed to simplify.

Binding happens in the before_agent_start hook. A model subsequently reading an index or finding a linked filename does not invoke that hook again within the request. The scripted index read demonstrates that the active menu remains standard afterward. No LFM3 host-computed query result is produced, so its generic completion guidance and pending-read gate cannot help these requests.

This diagnoses the present candidate population. It does not replace the earlier analysis of the original 71% benchmark or prove that the base model would fail these real-document tasks.

## Next implementation and measurement

The next useful prototype is a validated handoff from wiki navigation to routing. Keep the user's original request, accept only a uniquely established file target, validate the requested operation against that file, and ask for clarification or retain generic tools when intent or location is ambiguous. File resolution alone does not establish that an intent is supported; measure both stages separately.

Before activating a single-operation route in a real wiki workflow, account for required follow-up work such as update stamps, domain instructions and multi-file changes. The current route deactivates its Incise tools after success and retains native writer hiding for the request; a future handoff must not strand necessary follow-up operations. This is a design constraint from the implementation, not a measured model failure in this pilot.

Preserve these original prompts and zero-reach results. Check the new handoff and completion ceiling on copies first, then freeze a separately named candidate, common host composition, isolation tests, task oracles, session limits and decision rules before collecting model outcomes. Do not add paths or synthetic template wording to the original prompts and report the result as natural coverage.

## Impact and validation

Benchmark-impact classification: no model-facing effect. This change adds private intake/review support, a CPU-only fallback probe and documentation; it changes no production tool schema, prompt, refusal, executor or profile. Any future navigation/routing behavior change requires its own reach analysis and preregistered model measurement. All earlier synthetic claims retain their original scope. The generic completion note remains the current candidate; the query receipt remains excluded after its failed family gate.

Validation: eleven intake/privacy/path-safety tests pass; forty actual SDK sessions complete the CPU scripted probe; Markdown checks and git diff checks pass. Required Cargo formatting, Clippy and workspace tests pass. Required Python oracle operations, 125427 differential cases, schema checks, 32147-call replay consistency and Hermes plugin checks pass. No live-model success or latency claim is added.
