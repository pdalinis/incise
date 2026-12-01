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
* **SenseNova Loop 9B Q8:** `INCISE_PROFILE=auto pi --thinking off`
* **Unknown or changing model families:** `INCISE_PROFILE=standard pi`

For Ornith, configure its Pi model entry with `maxTokens: 2048` and `samplingParams.parallel_tool_calls: false`. The measured result used temperature 0.6, top-p 0.95, top-k 20, min-p 0, presence penalty 0, and repeat penalty 1 through llama.cpp.

For MiniCPM5, the measured result used the official Q8_0 checkpoint through llama.cpp, thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. The profile does not silently change provider decoding settings.

The package default is `standard` for model-agnostic compatibility. `auto` enables the measured `safe-routed` profile for Gemma, MiniCPM, Ornith, and Inkling 2 Mini. Incise 0.10 also selects the SenseNova workflow for the exact `sensenova-loop-9b-q8` identity; unknown families stay on `standard`. If a local provider exposes a generic model ID, set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, `INCISE_MODEL_FAMILY=inkling`, or `INCISE_MODEL_FAMILY=unknown`. Inkling detection is limited to 2 Mini identities; other generations remain unknown. Renamed SenseNova IDs do not inherit the canonical workflow.

After Pi starts, run `/incise-doctor`. It reports the requested and effective profiles, detected model family, selected binary, schema state, registered tools, and last route.

LFM3-specific support was abandoned on 25 November 2026 after the evaluation failed to demonstrate an overall editing benefit and incurred substantial latency overhead. No LFM3-specific profile or focus preview is provided. Historical evaluation records remain under `bench/`.

For Inkling 2 Mini, the measured local UD-Q3_K_XL setup used Pi SDK 1.0.4, a 32,768-token context, `maxTokens: 2048`, temperature 0.6, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, and presence penalty 0. Send native `reasoning_effort: "none"`; the model still emitted reasoning in this runtime. Select the local model separately; the plugin does not change decoding settings. Inkling uses Pi’s structured prompt options to keep the prompt’s tool list aligned with the active route, and receives the existing hash-bound inspection for checkbox edits.

## SenseNova Loop 9B Q8

<a id="experimental-sensenova-loop-9b-q8"></a>

Incise 0.10 adds an ordinary coding workflow for the exact local model ID `sensenova-loop-9b-q8` with Pi SDK 1.7.0. Select `INCISE_PROFILE=auto` or explicit `safe-routed`. Keep Pi's normal file and terminal tools, project instructions, skills and session history available. The package default remains `standard`; `auto` must be selected explicitly in Pi.

```bash
pi install npm:pi-incise@0.10.0
INCISE_PROFILE=auto pi --provider sensenova-local \
  --model sensenova-loop-9b-q8 --thinking off
```

Merge the [provider example](https://github.com/pdalinis/incise/blob/main/plugins/pi/examples/sensenova-models.json) into your Pi `models.json` without replacing other providers. The example is included in this package at `examples/sensenova-models.json`. The recorded local server is `http://127.0.0.1:8081/v1`: 131072-token context, 4096 output tokens, temperature 1, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, presence penalty 0 and disabled parallel calls. Template thinking is explicitly disabled; native reasoning-effort values are unsupported by this server. The example uses seed 307 for reproduction. Start a fresh conversation after upgrading and run `/incise-doctor` to inspect the effective profile and binary.

Prepared operations resolve their targets before inference. Fallback Incise writes perform real structural reads, bind the write to that input hash and attach a read-only checker report for the resulting hash. Use those actual receipts instead of repeating unchanged checks. Structural checks do not prove that requested values are correct. Unambiguous explicit typed key assignments and single quoted-item additions additionally reject conflicting values before writing; ambiguous syntax is left to the normal workflow. Incise never silently strips quotes or changes capitalization.

Generic file tools remain available for coding and narrow prose edits. Markdown structural writes are directed to the active prepared operation or appropriate Incise family. Pending approval and supported no-edit/prerequisite policies block Markdown mutations. Ordinary coding sessions retain real model-written replies and disk resume; the older Incise-only profile can finish prepared operations through native executor reports. These endpoints are distinct.

The [cross-host report](../../bench/SENSENOVA_CROSS_HOST_20261201.md) records the 0.10 candidate's exact sources, context and qualification status. Other model IDs, checkpoint quantizations, decoding recipes and arbitrary tool catalogs do not inherit its results. `INCISE_MODEL_FAMILY=unknown` with `auto` explicitly opts out of SenseNova hooks; a family override does not qualify a renamed model.

Historical result: the 0.8 restricted Pi profile passed 144/144 frozen-task workflows, including 18/18 table reads, under explicit `safe-routed`. Those were native executor results with restricted tools/context, not a qualification of 0.10 ordinary coding sessions. See the [original audit](../../bench/results/sensenova_loop_9b_q8_native_qualification_summary_v2_20261130.json) and [retained report](../../bench/SENSENOVA_LOOP_9B_Q8_20261130.md).

For a recognized approval-only request, Incise requests its existing read-only approval action and refuses other tool dispatches for that turn. The dispatch guard works even when a server ignores the named tool-choice hint. Ordinary coding tools stay registered and visible. Requests that also ask for inspection, a preview, explanation or other work retain normal model choice, as do explicit provider tool-choice settings and unsupported payload formats. Approval still authorizes only the requested edit; structural validation does not prove that the model preserved its wording.

A verified check receipt means the report matches the edited bytes. Use its literal status: clean requires zero findings; info, warning and error reports are not clean. Findings and their repair classes remain unchanged, and checking never applies an unsolicited repair.

## Tools

The default `standard` profile registers `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, `table_get`, `md_tables`, `md_lists`, and `md_outline`. Inspect document structure with the relevant read tool before editing, and follow the remedy in any Incise refusal. The former `measured` profile name remains an alias for `standard`.

Set `INCISE_PROFILE=safe-routed` to use guarded request routing directly, or use `auto` with a measured Gemma, MiniCPM, Ornith, or Inkling 2 Mini identity. The exact SenseNova ID uses the workflow described above. The routed profile retains standard tools as fallback. For requests it can prove unambiguous, it inspects current structure and replaces the broad surface for that turn with one small action-specific tool. Host-owned routes cover exact table reads and mutations, list relations and checkbox state, literal section insertion, append, deletion, rename, level changes and qualified body replacement, plus typed, create-only, delete, and compound frontmatter edits. Each write carries the inspected hash and permits one successful routed mutation. Ambiguous, unsupported, or structurally inconsistent requests fall back without reinterpretation.

`auto` selects once on the first model-bearing turn. Gemma, MiniCPM, Ornith, Inkling 2 Mini, and the canonical SenseNova ID use `safe-routed`; unknown identities use `standard`. `/incise-doctor` reports the requested profile, effective profile, model family, selection reason, and last route.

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
