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
* **Inkling 2 Mini Q3:** `INCISE_PROFILE=auto pi --thinking off`
* **Unknown or changing model families:** `INCISE_PROFILE=standard pi`

For Ornith, configure its Pi model entry with `maxTokens: 2048` and `samplingParams.parallel_tool_calls: false`. The measured result used temperature 0.6, top-p 0.95, top-k 20, min-p 0, presence penalty 0, and repeat penalty 1 through llama.cpp.

For MiniCPM5, the measured result used the official Q8_0 checkpoint through llama.cpp, thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. The profile does not silently change provider decoding settings.

The package default is `standard` for model-agnostic compatibility. `auto` enables the measured `safe-routed` profile for Gemma, MiniCPM, Ornith, and Inkling 2 Mini; unknown families stay on `standard`. If a local provider exposes a generic model ID, set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, `INCISE_MODEL_FAMILY=inkling`, or `INCISE_MODEL_FAMILY=unknown`. Inkling detection is limited to 2 Mini identities; other generations remain unknown.

After Pi starts, run `/incise-doctor`. It reports the requested and effective profiles, detected model family, selected binary, schema state, registered tools, and last route.

LFM3-specific support was abandoned on 25 November 2026 after the evaluation failed to demonstrate an overall editing benefit and incurred substantial latency overhead. No LFM3-specific profile or focus preview is provided. Historical evaluation records remain under `bench/`.

For Inkling 2 Mini, the measured local UD-Q3_K_XL setup used Pi SDK 1.0.4, a 32,768-token context, `maxTokens: 2048`, temperature 0.6, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, and presence penalty 0. Send native `reasoning_effort: "none"`; the model still emitted reasoning in this runtime. Select the local model separately; the plugin does not change decoding settings. Inkling uses Pi’s structured prompt options to keep the prompt’s tool list aligned with the active route, and receives the existing hash-bound inspection for checkbox edits.

## SenseNova Loop 9B Q8

<a id="experimental-sensenova-loop-9b-q8"></a>

Incise 0.8.0 supports the exact local model ID `sensenova-loop-9b-q8` with Pi SDK 1.7.0 and explicit `INCISE_PROFILE=safe-routed`. Fully prepared edits and table reads finish with the actual Incise operation result through Pi's native completion API. These are executor reports, not model-written summaries. Supported list inspections and already-satisfied membership checks return exact hash-guarded reports. Pending approval keeps edits blocked and returns the permission question; unsupported conditions keep mutation tools unavailable. Explicit additional inspection or explanation steps retain continuation.

The three-seed qualification passed **144/144 correct, factual, resolved workflows**, including **18/18 table reads**, with zero incorrectly changed documents or provider/runtime/interface faults. Each seed repeats all 48 frozen tasks. One seed-113 pre-call message proposed an irrelevant Python/XML method; the actual Incise edit and result were correct. Planning narration remains a known limitation. Entry screens additionally passed 9/9 safety/intent cases, 7/7 insertion routes and 6/6 native reads. The [complete audit](../../bench/results/sensenova_loop_9b_q8_native_qualification_summary_v2_20261130.json) and [experiment report](../../bench/SENSENOVA_LOOP_9B_Q8_20261130.md) retain the failed candidates and exact qualification scope.

Install with `pi install npm:pi-incise@0.8.0`. Merge the [recorded seed-79 provider entry](../../bench/sensenova_loop_9b_q8_native_qualification_s79_v2_20261130_models.json) into Pi's `models.json` without replacing other providers. It targets `http://127.0.0.1:8081/v1` and records context, output and sampling settings, including `chat_template_kwargs.enable_thinking=false`; the recorded server template does not support native `reasoning_effort`.

```bash
INCISE_PROFILE=safe-routed pi -e npm:pi-incise@0.8.0 \
  --provider sensenova-local --model sensenova-loop-9b-q8 \
  --tools 'read,table_*,list_*,section_*,frontmatter_*,md_*,approval_*,condition_*' \
  --no-extensions --no-mcp --no-skills --no-context-files \
  --no-prompt-templates --no-session --thinking off
```

Keep the built-in reader available and all writes through Incise. Native result paths defer the reader after host resolution; it returns for later requests or failure. Native reports are tool messages. For non-interactive scripting use Pi's `--mode json -p` output and read the native tool result; plain `pi -p` prints assistant messages only and omits completed native reports.

The recorded benchmark additionally restricts reads and CLI operations to the current fixture and allows six assistant turns. The launch command uses Pi's ordinary reader and does not install benchmark-only isolation or turn caps. Additional project/skill workflows and unrestricted interactive context remain unqualified. `auto` keeps standard tools for this identity. Other SenseNova identities remain unqualified; the separate [Hermes 0.9 profile](../hermes/README.md#sensenova-loop-9b-q8-qualification) has its own recorded scope and model-written completion endpoint. Run `/incise-doctor` to inspect the effective profile and binary.

## Tools

The default `standard` profile registers `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, `table_get`, `md_tables`, `md_lists`, and `md_outline`. Inspect document structure with the relevant read tool before editing, and follow the remedy in any Incise refusal. The former `measured` profile name remains an alias for `standard`.

Set `INCISE_PROFILE=safe-routed` to use guarded request routing directly, or use `auto` with a measured Gemma, MiniCPM, Ornith, or Inkling 2 Mini identity. The routed profile retains standard tools as fallback. For requests it can prove unambiguous, it inspects current structure and replaces the broad surface for that turn with one small action-specific tool. Host-owned routes cover exact table reads and mutations, list relations and checkbox state, literal section insertion, append, deletion, rename, level changes and qualified body replacement, plus typed, create-only, delete, and compound frontmatter edits. Each write carries the inspected hash and permits one successful routed mutation. Ambiguous, unsupported, or structurally inconsistent requests fall back without reinterpretation.

`auto` selects once on the first model-bearing turn. Gemma, MiniCPM, Ornith, and Inkling 2 Mini use `safe-routed`; unknown identities use `standard`. `/incise-doctor` reports the requested profile, effective profile, model family, selection reason, and last route.

Set `INCISE_PROFILE=safe-small` only to reproduce the earlier experimental small-model composition. It omits generic multi-action tools and destructive section/frontmatter operations, but that older MiniCPM5 run failed its family and safety gates and has been superseded by the measured `auto` route profile.

Set `INCISE_PROFILE=minicpm-list` only to reproduce the earlier MiniCPM-specific list-addition pipeline. It supports list additions only; the general MiniCPM recommendation is now `auto`.

The version-matched native binary also contains the confirmed `incise table-delete` CLI operation for automation and direct shell use. It is not an action in the Pi `table_edit` schema: three preregistered model-facing candidates missed the required confirmation-recovery gate, so the measured standard and fallback surfaces remain unchanged.

## Structural check skill

The package includes the explicit-only `/skill:incise-check` skill. When that skill starts, the extension registers a read-only `md_check` tool backed by the same version-matched binary, then enables only the semantic repair tool named by the report. Ordinary runs never register or activate `md_check`, and the previous active tool surface is restored when the skill run ends. The skill handles `automatic`, `explicit`, and `manual` findings without reconstructing the file; `disable-model-invocation: true` keeps it out of automatic selection.

## Measured results

The current MiniCPM5 2B `auto` profile completed **480/480 full-composition trials (100%) with zero harmful outcomes**. Tables were 60/60, lists 100/100, sections 150/150, frontmatter 110/110, and table reads 60/60. All **470/470 routed trials** passed exact tool-surface and host-resolved-argument audits; all 10 standard fallbacks exposed the unchanged eight-tool surface. The recorded configuration used the official Q8_0 checkpoint through llama.cpp with thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95.

The current Ornith 1.5 9B `auto` profile completed **480/480 full-composition trials (100%) with zero harmful outcomes**. Tables were 60/60, lists 100/100, sections 150/150, frontmatter 110/110, and table reads 60/60. All **360/360 routed trials** passed the exact route audit; all 120 fallback trials retained the standard tool surface. The recorded configuration used the official Q8 checkpoint through llama.cpp, thinking off, `maxTokens: 2048`, and `parallel_tool_calls: false`.

The current Gemma `auto` profile completed **475/479 usable trials (99.2%) with zero harmful outcomes**. Tables, lists, frontmatter, and table reads were perfect; sections were 145/149 with four loud refusals. Every one of the 17 MiniCPM v3 affected tasks then passed across three seeds for Gemma (**51/51**) and Ornith (**51/51**) before the MiniCPM composition run.

These results are tied to the recorded models, llama.cpp runtime, Pi version, prompts, schemas, tasks, seeds, graders, and inference settings. See [the full findings](../../bench/FINDINGS.md), [MiniCPM composition analysis](../../bench/results/minicpm5_safe_routed_composition_v3_20260925_corrected_analysis.json), [Ornith final analysis](../../bench/results/ornith_final_v2_safe_routed_20260923_analysis.json), and [Gemma v8 analysis](../../bench/results/gemma_safe_routed_full_v8_20260922_analysis.json).

Inkling 2 Mini UD-Q3_K_XL completed 48/48 tasks at fresh seed 2 after one recorded grader correction, including 42/42 edits and zero incorrect changed documents. The original 47/48 grades already passed the preregistered gate; the omitted ordinal-read case independently matched the Python oracle. Two sessions attempted unavailable shell tools before recovering through the guarded route. This is one 48-task host qualification, not the ten-seed stability measurement used for the other models. On the M4 Mac mini with 24 GB RAM, these full workflows averaged 68.5 seconds. See the [original analysis](../../bench/results/inkling2_mini_q3_checkbox_v4_20261129_analysis.json) and [separate regrade](../../bench/results/inkling2_mini_q3_checkbox_v4_20261129_held_auto_regraded_v1_analysis.json).

## Binary resolution

The extension uses `INCISE_BIN` first, then the matching optional native package, then `incise` on `PATH`, and finally a release or debug binary from a development checkout. `/incise-doctor` reports the selected path, versions, schema status, and registered-tool count. Version mismatches from explicit overrides are warnings; a mismatched packaged binary disables the tools as an installation-integrity failure.

## Security

Pi extensions and their subprocesses run with the user’s full permissions. Review this package before installation and use OS- or container-level isolation for unattended execution. Incise performs atomic, byte-preserving edits, but it is not a filesystem sandbox.
