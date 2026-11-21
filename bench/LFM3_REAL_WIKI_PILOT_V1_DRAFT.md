# Base LFM3 real-document wiki pilot v1 draft

## Status and scope

The real-model pilot remains a draft, not a frozen preregistration or a completed model experiment. Using the discovered wiki as a steerable working candidate, a private byte-preserving snapshot of fifteen documents and twenty authored prompts was prepared. Wording was frozen before route discovery. Source selection has not received a separate user confirmation; no request history was supplied. Goldens and review requirements remain draft, and the pack is not admitted for GPU collection. bench/wiki_pilot.py prepares private snapshots, isolated paired trial directories, opaque commitments and mechanical review evidence; it performs no model inference.

CPU-only discovery is now complete for those twenty prompts. None binds an LFM3 route. Forty real SDK sessions with scripted responses produced identical provider requests in both profiles, including after a native index read and structural outline read. See LFM3_REAL_WIKI_REACH_V1_REPORT.md and results/lfm3_real_wiki_reach_v1_20261121.json. This measures routing coverage and bounded exchange equality, not model correctness or latency. The paired GPU comparison is not launched because its treatment has zero reach on these prompts. A single-condition reliability pilot remains optional future work after the full host boundary and rubrics are ready.

The current experimental LFM3 profile is implemented in Pi. Running it on real wiki documents evaluates that integration on those documents; it does not establish a Hermes deployment result. Preserve the implementation with its generic completion note and existing routing/tool gates. The query receipt remains excluded: its full-family gate failed, with about 10% lower pooled latency and a slower second seed. Historical result pools and dispositions remain unchanged.

## Private intake and source preservation

Use an explicitly selected Markdown snapshot with enough index/instruction/link targets to support each task. Do not silently manufacture missing pages or copy synthetic benchmark fixtures and call them real traffic. Explicit inputs must be regular files with no symlink traversal. Source bytes, CRLF, escapes and missing final newlines are copied verbatim and hashed. The live wiki is never edited, reformatted, permission-changed or used as an output directory. Recheck the selected live sources before trial creation and during final review; a concurrent external change stops that snapshot run and requires a newly named snapshot.

Source copies, prompts, original requests, references, expected outputs, runtime logs and traces belong in an owner-only private work directory outside both the Git repository and live wiki. The utility refuses private task packs stored inside the repository. Public evidence may contain generic task IDs, category/provenance counts, aggregate metrics and opaque hash commitments only. No file-name lists, personal snippets, task text, references or per-document identities are automatically committed. Runtime traces must never pass through the synthetic campaigns auto-stage-every-trace finalizers.

Each task/condition gets a fresh copy of the same frozen snapshot. Agent state and traces live outside its wiki directory. Model-input preparation includes the unchanged prompt and runtime paths, with no rubric, answer key or task-specific expected-file list. Snapshot additions, content changes and source-manifest changes are detected before reuse. Neither preparation nor trial directories are overwritten.

## Twenty requests and honest provenance

Use twenty representative requests, preferably replayed requests if supplied. Otherwise author realistic tasks from the selected real documents and label every such case authored-from-real-documents. Do not call authored tasks observed user traffic. Include reads, edits, ambiguous requests and unsupported constraints, with the actual mix declared before discovery; include navigation or cross-file reads where the selected host supports them. Natural wording must be frozen before inspecting route coverage. Do not rewrite it into the twelve supported synthetic templates, add a File envelope, or make it easier after seeing a fallback.

Each private task requires a generic ID (pilot-001 etc.), category, provenance, unchanged copy-relative prompt, required snapshot inputs, a reviewed reference and explicit review requirements. Edits also need frozen expected output hashes, established on copies with the appropriate Incise semantic operations. Root/domain wiki instructions must be inspected for conventions. Replayed absolute live paths need a separately reviewed copy-safe version, preserving the original privately; the utility refuses prompts that name the live source root. Do not silently rewrite path literals that may themselves be the requested content. Intake can prepare a smaller draft set, but its ready check reports the twenty-task condition as unmet.

## Fixed comparison and discovery before GPU

The intended comparison is standard Incise against the current explicit lfm3-routed profile, both using the same frozen package and identical native/wiki navigation composition. The known package identity is recorded under bench/results/lfm3_guidance_integration_v1_20261121_package.json. Shared instructions, index access and bounded literal file-finding/content-search behavior must be identical across conditions. Navigation tools must remain available in both, including when production preserves them as foreign tools. Do not hide a real navigation alternative merely to force Incise uptake.

The completed CPU reach check used the actual SDK with native read/edit/write and the eight standard Incise tools. It did not implement the future full wiki navigation/instruction composition. All twenty prompts fell back; each profile had identical initial requests and identical requests/results after the two scripted reads. Source inspection also found that binding occurs only at before_agent_start against the original prompt; retrieved index paths do not trigger a second binding attempt. This is enough to stop the current paired GPU comparison. It is not universal executor equivalence or a model reliability result.

Before a future GPU comparison, complete the common wiki host boundary and determine differential reach without altering the frozen natural requests. If both conditions still expose equivalent behavior, any shared twenty-case reliability run must be labelled as such rather than presented as forty treatment/control sessions. If a new navigation-to-routing handoff changes reach, treat it as a separately specified candidate and freeze its package, common context, first requests, runtime, seeds, endpoints and stopping rules before outcomes. Keep all prior zero-reach evidence.

No exploratory rewriting or training is part of this pilot. The earlier proposed seed 2201, eight-turn limit, 8192 output tokens and 300-second deadline were draft choices and have not been frozen. Navigation, domain instructions, date checks, required edit stamps and multi-file work must be included in a deterministic completion ceiling before choosing realistic session limits. No new model outcomes have been collected under those draft limits.

## Required runtime boundary and preflight

The future model runner must confine all native reads/writes, navigation and every Incise CLI invocation to the copied wiki, including host-side route inspection. It must not expose an arbitrary shell, network action, real-wiki mutation or oracle directory. Copy-only protection requires actual tests for absolute paths, traversal, symlinks, new-file writes, route binding, rollback/refusals and multi-file operations, not just output grading. Run agents under the ordinary filesystem sandbox with the live source outside writable roots; do not blanket-escalate model workers. If that isolation cannot be established for the selected source, remain CPU-only until a write-denying boundary is in place. Do not change permissions on the real wiki as a substitute.

Disable implicit skills, project context and account/network discovery outside explicitly frozen shared wiki instructions. Add only the navigation capabilities needed for the declared Markdown workflow and freeze them as part of the new composition. Required rubric/reference files remain outside the model-visible root even though the trusted scorer can read them. Before inference, validate successful edits/reads, negative confinement, intentional fallback, source-byte invariance, model/oracle separation, private artifact permissions, exact paired inputs and raw capture/parser operation. The current intake utility is a preparation boundary, not a claim that this model-execution boundary is already implemented.

## Scoring and decision procedure

Grade actual final answers and requested file changes against the frozen private rubrics. Preserve canonical Incise goldens as mechanical evidence, but do not declare prose correct merely because a file hash matches. The utility reports changed files, unexpected changes, file-scope compliance and exact golden matches; wrong edits within an allowed file do not pass mechanical preservation. Every outcome initially remains needs_blinded_review. Review task completion, semantic/file preservation and wiki tool-policy compliance separately, with arm labels hidden while judgments are recorded. Record explanations for ambiguous tasks and acceptable alternatives; do not change the rubric after outcomes.

Report counts by task type and provenance, routing coverage, first-attempt completion, clarification/refusal behavior, file damage, retries/extra calls, output tokens, paired completed-case median latency, slowest cases and timeout counts. Timeouts remain failures/censored observations; never discard them to claim a speed gain. Any live-source change or confinement/provenance/runtime failure stops collection. Any harmful copied-document change is an outcome requiring review, not an efficacy reason to erase the trial.

This is a descriptive real-document pilot, not a shipping gate or a promise of a 20% speedup. A completion/safety threshold and reviewer procedure must be finalized with the actual twenty tasks before preregistration. Findings should choose the next intervention: routing coverage, tool/schema mistakes, final-answer reasoning cost, or persistent model errors. No automatic model-profile selection, release, fine-tuning or broad data publication follows from this pilot.

## Intake commands and remaining inputs

Keep task JSON private. A pack has schema_version=1, an explicit files list and tasks with id/category/provenance/prompt/inputs/expected_files/rubric/reviewed fields. expected_files maps edited relative Markdown paths to SHA-256 values. rubric contains a private reference and a nonempty requirements list. Both conditions are standard and lfm3-routed. The intake utility accepts no model execution command.

Example workflow after the source, task pack and host composition are established:

```bash
python3 bench/wiki_pilot.py prepare --source /path/to/wiki --tasks /private/tmp/pilot-input/tasks.json --work /private/tmp/pilot-run
python3 bench/wiki_pilot.py ready --work /private/tmp/pilot-run
python3 bench/wiki_pilot.py commitment --work /private/tmp/pilot-run
python3 bench/wiki_pilot.py trial --work /private/tmp/pilot-run --task pilot-001 --condition standard
python3 bench/wiki_pilot.py review --work /private/tmp/pilot-run --task pilot-001 --condition standard
```

bench/wiki_route_reach.py is a separate CPU-only fallback probe. It uses a new owner-only directory, a stable copied cwd in both arms, the existing scripted-response worker, and no live provider. It compares exact requests and results through a native read and structural outline read. It deliberately refuses a bound route or a different tool composition; it is not the full model runner or a general treatment evaluator. Its private input accepts draft prompts without requiring finished grading oracles.

The next implementation question is a validated handoff from wiki navigation to routing. It must preserve the original request, refuse ambiguous file selection, retain generic fallback for unsupported intent, and support required follow-up edits rather than strand them after a single successful operation. Finish that deterministic ceiling and boundary work before a new candidate preregistration. Source/provenance choices remain steerable; do not present the current authored candidate set as observed traffic or this draft as a launched model benchmark.
