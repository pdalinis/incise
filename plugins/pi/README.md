# pi-incise

Structured, byte-preserving Markdown tools for [Pi](https://pi.dev). The package supplies eight tools backed by the native Incise CLI and does not download or compile code during installation.

## Install

Install the stable release with:

```bash
pi install npm:pi-incise
```

Prebuilt binaries are provided for macOS arm64/x64 and glibc Linux arm64/x64. Windows and musl Linux are not supported in v1.

## Recommended model setups

Choose the profile when starting Pi:

* **Ornith 1.5 9B (recommended):** `INCISE_PROFILE=auto pi --thinking off`
* **Gemma (recommended):** `INCISE_PROFILE=auto pi`
* **MiniCPM5 2B (recommended):** `INCISE_PROFILE=auto pi --thinking off`
* **Unknown or changing model families:** `INCISE_PROFILE=standard pi`

For Ornith, configure its Pi model entry with `maxTokens: 2048` and `samplingParams.parallel_tool_calls: false`. The measured result used temperature 0.6, top-p 0.95, top-k 20, min-p 0, presence penalty 0, and repeat penalty 1 through llama.cpp.

For MiniCPM5, the measured result used the official Q8_0 checkpoint through llama.cpp, thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. The profile does not silently change provider decoding settings.

The package default is `standard` for model-agnostic compatibility. `auto` enables the measured `safe-routed` profile for Gemma, MiniCPM, and Ornith; unknown families stay on `standard`. If a local provider exposes a generic model ID, set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, or `INCISE_MODEL_FAMILY=unknown`.

After Pi starts, run `/incise-doctor`. It reports the requested and effective profiles, detected model family, selected binary, schema state, registered tools, and last route.

## Tools

The default `standard` profile registers `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, `table_get`, `md_tables`, `md_lists`, and `md_outline`. Inspect document structure with the relevant read tool before editing, and follow the remedy in any Incise refusal. The former `measured` profile name remains an alias for `standard`.

Set `INCISE_PROFILE=safe-routed` to use guarded request routing directly, or use `auto` with a measured Gemma, MiniCPM, or Ornith identity. The routed profile retains standard tools as fallback. For requests it can prove unambiguous, it inspects current structure and replaces the broad surface for that turn with one small action-specific tool. Host-owned routes cover exact table reads and mutations, list relations and checkbox state, literal section insertion, append, deletion, rename, level changes and qualified body replacement, plus typed, create-only, delete, and compound frontmatter edits. Each write carries the inspected hash and permits one successful routed mutation. Ambiguous, unsupported, or structurally inconsistent requests fall back without reinterpretation.

`auto` selects once on the first model-bearing turn. Gemma, MiniCPM, and Ornith use `safe-routed`; unknown identities use `standard`. `/incise-doctor` reports the requested profile, effective profile, model family, selection reason, and last route.

Set `INCISE_PROFILE=safe-small` only to reproduce the earlier experimental small-model composition. It omits generic multi-action tools and destructive section/frontmatter operations, but that older MiniCPM5 run failed its family and safety gates and has been superseded by the measured `auto` route profile.

Set `INCISE_PROFILE=minicpm-list` only to reproduce the earlier MiniCPM-specific list-addition pipeline. It supports list additions only; the general MiniCPM recommendation is now `auto`.

The version-matched native binary also contains the confirmed `incise table-delete` CLI operation for automation and direct shell use. It is not an action in the Pi `table_edit` schema: three preregistered model-facing candidates missed the required confirmation-recovery gate, so the measured standard and fallback surfaces remain unchanged.

### Experimental base LFM3 routing

For local evaluation of this source checkout, set `INCISE_PROFILE=lfm3-routed` when loading its extension. The profile binds supported requests to current Markdown structure and literal values in the host. During a validated route, it exposes one small Incise action and hides native `read`, `edit` and `write`. Native `read` returns immediately after success; native `edit` and `write` stay hidden for the rest of that request. A new user request restores previously available tools before resolving its route or standard fallback. Other host tools are preserved, and the original user message stays intact.

For supported reads, `table_query` takes no arguments and returns exact source cells, columns, matched count and total count as JSON, followed by a completion note. The note explains that zero or multiple matches are valid complete results and that total counts source rows before filtering. Raw read remains available after success. The host must interpret the complete query: OR expressions, contradictory predicates, unrecognized restrictions, and ambiguous table or column names fall back to the standard tools. A quoted value containing AND or OR is treated literally. Source changes before or during a query are refused, and a query can succeed once per request.

Ordinary requests may use the following form:

```text
In `wiki.md`, Which packages in the Packages table are priority high?
In `wiki.md`, List every component in the Components table with its status and owner.
In `wiki.md`, Remove the retired-api row from the Components table.
```

The existing single-line file/task/preservation envelope is also supported for evaluation. Editing requests use the established routing grammar; unsupported envelopes and conditional or negative framed edits retain standard fallback. The read parser deliberately supports a narrow language rather than arbitrary paraphrases. A successful tool result does not prove that the model will repeat every cell correctly in its final prose.

In the preregistered broader test, 24 synthetic wiki tasks repeated at two fresh seeds scored 48/48 exact structured-task successes with pending-read gating versus 38/48 with read available. Both conditions had zero harmful changes, and all eight unsupported-request trials per condition retained safe fallback. Limited final-answer checks were 22/24 with gating versus 23/24 in control; mean elapsed time rose from 94 to 161 seconds, and generated tokens roughly doubled. These results establish more reliable structured-tool use in the measured read/edit/write plus Incise host, without an improvement claim for final prose or efficiency. Post-success reading remains possible. See `bench/LFM3_READ_RETENTION_V1_REPORT.md` in the repository for exact scopes and controls.

Before the completion-note change, the pending-read integration matched its measured wrapper across 90 paired CPU replay/probe cases: 344 outgoing provider-request pairs were byte-identical, with matching tool results and final documents. This reused saved model responses without new inference; see `bench/LFM3_READ_INTEGRATION_V1_REPORT.md` for the package identities and coverage.

A separate preregistered table-read experiment tested the completion note with raw read retained. Across twelve supported synthetic requests at two fresh seeds, both arms returned exact query data in 24/24 trials. Limited final-answer checks improved from 22/24 to 24/24; mean elapsed time fell from 96 to 69 seconds, generated tokens fell by 29%, and extra raw-read attempts fell from 15 to 5. These results cover the measured note and task panel, not arbitrary wiki traffic or all final-prose claims; see `bench/LFM3_QUERY_GUIDANCE_V1_REPORT.md`.

This remains an explicit experimental profile. `auto` continues to select `standard` for LFM3. The profile does not change decoding settings, and this checkout change does not publish a release.

The subsequent packaged retention comparison completed 112 sessions. Both packages scored 48/48 exact supported tasks with no harmful changes, and all eight unsupported trials per package retained safe fallback. Limited read-answer checks were 24/24 with guidance versus 23/24 without. Average read time fell from 95 to 78 seconds (17%), which missed the preregistered 20% efficiency threshold; the overall retention gate failed. The earlier 28% prototype speed gain therefore did not fully replicate. The note remains experimental; see `bench/LFM3_GUIDANCE_RETENTION_V1_REPORT.md` for the complete results.

#### Unreleased focus preview

The source checkout also includes a general focus preview, enabled with both `INCISE_PROFILE=lfm3-routed` and `INCISE_LFM3_FOCUS=1`. It lets the model discover a file and select a structure with `md_focus`, then use short semantic tools bound to that file, target and source hash. Each successful edit consumes the selection; another edit requires fresh focus. Unsupported prose corrections and new documents can use the explicit standard escape.

The extracted package has passed scripted SDK safety and workflow-equivalence checks with Pi SDK 1.0.4. Complete model correctness and latency gates remain pending. Optional `INCISE_LFM3_NAVIGATION=bounded` adds the index-introduction/search guidance under evaluation; its default is `default`. Neither preview option changes automatic model selection or provider sampling.

The controlled copied-wiki study supplies its own scoped search, date lookup, source instructions and confinement. The Pi extension retains the host’s configured tools and does not install those study helpers. See `LFM3_FOCUS_INTEGRATION_DRAFT.md` for the integration status and remaining release requirements.

## Structural check skill

The package includes the explicit-only `/skill:incise-check` skill. When that skill starts, the extension registers a read-only `md_check` tool backed by the same version-matched binary, then enables only the semantic repair tool named by the report. Ordinary runs never register or activate `md_check`, and the previous active tool surface is restored when the skill run ends. The skill handles `automatic`, `explicit`, and `manual` findings without reconstructing the file; `disable-model-invocation: true` keeps it out of automatic selection.

## Measured results

The current MiniCPM5 2B `auto` profile completed **480/480 full-composition trials (100%) with zero harmful outcomes**. Tables were 60/60, lists 100/100, sections 150/150, frontmatter 110/110, and table reads 60/60. All **470/470 routed trials** passed exact tool-surface and host-resolved-argument audits; all 10 standard fallbacks exposed the unchanged eight-tool surface. The recorded configuration used the official Q8_0 checkpoint through llama.cpp with thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95.

The current Ornith 1.5 9B `auto` profile completed **480/480 full-composition trials (100%) with zero harmful outcomes**. Tables were 60/60, lists 100/100, sections 150/150, frontmatter 110/110, and table reads 60/60. All **360/360 routed trials** passed the exact route audit; all 120 fallback trials retained the standard tool surface. The recorded configuration used the official Q8 checkpoint through llama.cpp, thinking off, `maxTokens: 2048`, and `parallel_tool_calls: false`.

The current Gemma `auto` profile completed **475/479 usable trials (99.2%) with zero harmful outcomes**. Tables, lists, frontmatter, and table reads were perfect; sections were 145/149 with four loud refusals. Every one of the 17 MiniCPM v3 affected tasks then passed across three seeds for Gemma (**51/51**) and Ornith (**51/51**) before the MiniCPM composition run.

These results are tied to the recorded models, llama.cpp runtime, Pi version, prompts, schemas, tasks, seeds, graders, and inference settings. See [the full findings](../../bench/FINDINGS.md), [MiniCPM composition analysis](../../bench/results/minicpm5_safe_routed_composition_v3_20260925_corrected_analysis.json), [Ornith final analysis](../../bench/results/ornith_final_v2_safe_routed_20260923_analysis.json), and [Gemma v8 analysis](../../bench/results/gemma_safe_routed_full_v8_20260922_analysis.json).

## Binary resolution

The extension uses `INCISE_BIN` first, then the matching optional native package, then `incise` on `PATH`, and finally a release or debug binary from a development checkout. `/incise-doctor` reports the selected path, versions, schema status, and registered-tool count. Version mismatches from explicit overrides are warnings; a mismatched packaged binary disables the tools as an installation-integrity failure.

## Security

Pi extensions and their subprocesses run with the user’s full permissions. Review this package before installation and use OS- or container-level isolation for unattended execution. Incise performs atomic, byte-preserving edits, but it is not a filesystem sandbox.
