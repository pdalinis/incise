# LFM3 focus public workflow panel v1

## Scope and status

This panel retains the twenty natural, file-free prompts and three source-document hashes frozen in `lfm3_focus_public_tasks_v1.json`. It reuses public synthetic documents from the earlier fresh-task panel. It is a workflow and operation-coverage check, not an independent real-wiki sample. No live model score is established by the builder or scripted ceilings.

`wiki_public_panel.py` adds a public wiki index, shared root instructions, and domain instructions without changing any original source fixture. Each case starts from the same six-file snapshot. The nineteen edit requests cover table, list, section, typed metadata, and multi-file changes; the twentieth request requires clarification without mutation.

## Expected documents and instruction policy

The builder copies the three frozen documents and uses only Incise semantic operations to construct setup and golden documents. For every operation it compares the CLI result byte-for-byte with the independent Python oracle and runs `incise check`. It records findings without repairing unrelated content. A failed comparison stops preparation.

The shared domain policy requires a date-tool call and one update stamp per changed content file. Stamps belong in the main heading’s own body, above its first subsection. This keeps update metadata outside a subsection whose entire body the user asked to replace exactly. Guard cases retain all bytes. Expected full-tree hashes include the instruction and index files. Final model answers and policy compliance still require review; matching hashes alone do not certify task success.

## Reproduction

Build the CLI and install the Pi SDK using the repository setup. Use an explicit package entry: the current checkout for development, or a separately extracted frozen package for a package comparison. Every work directory and CPU run name must be new; preserve failed attempts.

```bash
python3 bench/test_wiki_public_panel.py
python3 bench/wiki_public_panel.py prepare \
  --work /private/tmp/incise-focus-public-example \
  --binary target/debug/incise
python3 bench/wiki_public_panel.py cpu \
  --work /private/tmp/incise-focus-public-example \
  --binary target/debug/incise \
  --sdk plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js \
  --package plugins/pi/extension/index.ts \
  --name cpu-v1
```

Preparation freezes the trusted local date unless `--stamp-date` is supplied. Scripted collection refuses a different date, CLI, baseline, builder, or prompt population. It drives both conditions through the actual copied-wiki host and SDK, with teacher calls supplied by the harness and every fetch mocked. There is no live-provider fallback. Traces, grading data, and goldens remain outside the model-visible snapshot. The scripted result establishes an execution ceiling, not model accuracy or latency.

## Benchmark impact and release boundary

Benchmark impact classification for the original builder: no model-facing effect on existing recorded pools or the then-frozen private wiki campaign. The builder adds no production tool. A live comparison using this setup requires a committed composition-wide measurement plan, runtime and request identities, fixed seeds, grading rules, and a stopping rule before inference.

At the original setup freeze, generic focus lived outside the production entry point. It now has a separately tested package preview requiring two explicit opt-ins; see plugins/pi/LFM3_FOCUS_INTEGRATION_DRAFT.md and LFM3_FOCUS_SDK_STATE_V1_REPORT.md. Those later integration changes do not refresh this panel’s historical results. Existing narrow-route results remain scoped to their recorded prompts, tool schemas, hosts and runtimes. Neither a deterministic ceiling nor this public panel establishes a general LFM3 release claim, Hermes support or a private-wiki model result. The new full navigation campaign retains its own preregistered decision gate.

## Recorded deterministic preflight

The dated public setup v2 completed all forty actual-SDK scripted sessions with exact final file maps. The pinned b11960 native parser reproduced all 360 scripted generations and their delivered calls. See `results/lfm3_focus_public_v1_20261121_preflight.json` for identities and preservation hashes. The first setup attempt is retained separately: it stopped on the final guard script because that script requested a standard outline tool hidden by focus mode. The corrected full rerun uses the shared read tool for clarification, retains every original prompt and expected document, and pools no earlier sessions. No model inference occurred in either public attempt.

The independent private focus v1 stage subsequently closed after three sessions on a cancellation-tail slot check. Its deadline outcome and all completed records are retained in a separate partial disposition, `results/lfm3_wiki_focus_v1_20261121_partial.json`. This establishes no private workflow score and does not advance the release gate.

## Runtime control and reader prototype

The separately preregistered cache timing control completed all eight bounded public-context requests at commit adb9e1df. Both episodes began uncached. All three later cached contexts reused tokens, and their summed prompt-processing time was 71.2% lower; total later elapsed time was 38.0% lower. These are descriptive timing observations with 128-token output caps and fixed block order, not editing successes or a general speedup. See `results/lfm3_cache_control_v1_20261121_analysis.json`. Whole workflows with normal output budgets still require a new plan and grading.

The independent `wiki_read_status.ts` prototype adds separate end-of-file metadata only when the actual SDK output equals the captured source tail and reaches its end. Its actual-SDK tests cover full and tail reads, user-limited windows, byte/line truncation, CRLF, empty content, errors and aborts. It does not reread files, alter source bytes or certify truncated output. It was initially unwired at c1168ed1. The new `LFM3_WIKI_EOF_V1_PLAN.md` comparison activates it only through an explicit evaluation-host flag, with first-request-cold/within-session-cache behavior shared by both arms and no production activation. The public family panel was also rerun after focus-binding safety and description changes; `results/lfm3_focus_public_v2_20261121_preflight.json` records its deterministic ceiling. Neither ceiling replaces model workflow measurement.

## Installed package ceiling and sealed scoring

A new, separately named public setup exercises the actual extracted navigation-preview archive. Both standard control and packaged-focus scripts complete all twenty frozen public tasks, forty sessions total, with exact full-tree canonical maps. The bounded focus scripts read the index introduction and query only that index using words from the unchanged original request. The pinned native parser reproduces all 380 scripted generations. See results/lfm3_focus_public_package_v1_20261121_preflight.json. This preserves earlier setup attempts and establishes no public-panel model accuracy or speed.

The public CPU runner now accepts --integration package, --navigation bounded and --cache-policy within-session for this configuration; defaults retain the earlier wrapper behavior. Use a new prepared work directory whenever the builder identity changes. The actual archive, CLI, SDK, builder/helper identities and every failed attempt remain distinct. This builder change does not alter the frozen active private-navigation campaign.

The separate wiki_navigation_analysis.py implementation applies the first-stage fixed gate only after all forty sessions are terminal and their factual/policy review is sealed. Nine synthetic tests cover completeness, no baseline-correct regression, all-edit/all-guard requirements, harmful/budget outcomes, inclusive timing thresholds, nearest-rank p95, paired-correct timing, refusal of partial/live analysis and detection of judgments changed after sealing. These tests use no model outcomes. The analyzer does not grant a release pass or implement automatic second-seed advancement. Benchmark impact: post-collection analysis and independent CPU tooling only; no active provider/executor change.

The analyzer now also accounts for every request attempt, first-versus-later prompt/decoding costs, provider timing/reasoning coverage, SDK tokens, focus/escape calls, index navigation, repeat read arguments and shortened-match follow-up attempts. Missing captures or timing fields remain visible rather than becoming zero-cost observations. Repeat/follow-up counts do not automatically label a read redundant or a recovery complete. Three further synthetic cases bring the analyzer suite to twelve passing tests, including missing provider fields, cancelled SSE frames and incomplete accounting denominators. The fixed decision gates remain unchanged; no live answers or efficacy outcomes were inspected to implement these diagnostics.
