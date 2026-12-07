# pi-incise

Structured, byte-preserving Markdown tools for [Pi](https://pi.dev). The package supplies eight tools backed by the native Incise CLI and does not download or compile code during installation.

## MiniCPM5-15B-A2.5B

Install `pi install npm:pi-incise@0.10.0`. The exact `MiniCPM5-15B-A2.5B` identity selects its measured workflow with `INCISE_PROFILE=auto`. Merge [the ModelBest example](examples/minicpm5-moe-models.json) into your existing Pi configuration and set `MODELBEST_API_KEY`. Select `modelbest` and keep thinking off. Cost fields are unconfigured placeholders. If using a separate CLI, select the matching `0.10.0` binary through `INCISE_BIN`.

The Pi SDK 1.7.0 recipe completed 96/96 structural workflows, 50/50 fresh workflows and 10/10 retained-session turns during RC qualification. Stable promotion and subsequent main integration validate the qualified `auto` recipe through actual-host request/execution equivalence; the separately selected experimental profiles retain their own scope. Fully owned edits and queries can finish through native executor receipts; other requests retain model continuation. Ordered structural batches execute sequentially for this exact model. Native tools remain available for code and paragraph edits. See [setup, evidence and limits](../../MINICPM5_MOE.md).

This hosted recipe uses 131072 context tokens, a 4096-token output cap, temperature 1.0, top-p 0.95 and disabled parallel calls. Its 2.5B active parameters are part of a 15B-total MoE; it is distinct from the local MiniCPM5 2B Q8 recipe and its 8192-token output cap.

## Install

Install the stable release with:

```bash
pi install npm:pi-incise
```

Prebuilt binaries are provided for macOS arm64/x64 and glibc Linux arm64/x64. Windows and musl Linux are not supported in v1.

## Recommended model setups

Choose the profile when starting Pi:

* **MiniCPM5-15B-A2.5B (ModelBest API):** `INCISE_PROFILE=auto pi --thinking off`; use the [0.10.0 hosted recipe](../../MINICPM5_MOE.md).
* **Ornith 1.5 9B (recommended):** `INCISE_PROFILE=auto pi --thinking off`
* **Gemma (recommended):** `INCISE_PROFILE=auto pi`
* **MiniCPM5 2B (recommended):** `INCISE_PROFILE=auto pi --thinking off`
* **Inkling 2 Mini Q3:** `INCISE_PROFILE=auto pi --thinking off`
* **SenseNova Loop 9B Q8:** `INCISE_PROFILE=auto pi --thinking off`
* **Unknown or changing model families:** `INCISE_PROFILE=standard pi`

For Ornith, configure its Pi model entry with `maxTokens: 2048` and `samplingParams.parallel_tool_calls: false`. The measured result used temperature 0.6, top-p 0.95, top-k 20, min-p 0, presence penalty 0, and repeat penalty 1 through llama.cpp.

For MiniCPM5 2B, the recorded result used the official Q8_0 checkpoint through llama.cpp, thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. The hosted MiniCPM5-15B-A2.5B model uses the separate [ModelBest recipe](../../MINICPM5_MOE.md), including a 4,096-token output cap. The profile does not silently change provider decoding settings.

The package default is `standard` for model-agnostic compatibility. `auto` enables the measured `safe-routed` profile for Gemma, MiniCPM, Ornith, and Inkling 2 Mini. Incise 0.10 also selects the SenseNova workflow for the exact `sensenova-loop-9b-q8` identity; unknown families stay on `standard`. If a local provider exposes a generic model ID, set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, `INCISE_MODEL_FAMILY=inkling`, or `INCISE_MODEL_FAMILY=unknown`. Inkling detection is limited to 2 Mini identities; other generations remain unknown. Renamed SenseNova IDs do not inherit the canonical workflow.

After Pi starts, run `/incise-doctor`. It reports the requested and effective profiles, detected model family, selected binary, schema state, registered tools, and last route.

LFM3-specific support was abandoned on 25 November 2026 after the evaluation failed to demonstrate an overall editing benefit and incurred substantial latency overhead. No LFM3-specific profile or focus preview is provided. Historical evaluation records remain under `bench/`.

For Inkling 2 Mini, the measured local UD-Q3_K_XL setup used Pi SDK 1.0.4, a 32,768-token context, `maxTokens: 2048`, temperature 0.6, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, and presence penalty 0. Send native `reasoning_effort: "none"`; the model still emitted reasoning in this runtime. Select the local model separately; the plugin does not change decoding settings. Inkling uses Pi’s structured prompt options to keep the prompt’s tool list aligned with the active route, and receives the existing hash-bound inspection for checkbox edits.

## Mellum 2.1 Instruct Q8

**Experimental developer preview, not a qualified beta or release candidate.** Version `0.10.0-preview.2` adds opt-in Mellum support for exact model ID `mellum21-instruct-q8` with `INCISE_PROFILE=safe-routed`. Pi is the primary development target; Hermes remains a preview with unfinished full current-source actual-model qualification. Mellum is not selected by `auto`.

The preceding-source exposed Pi diagnostic passed **24/28** strict workflows, with **two incorrect changed documents** and **three false completion reports**. One pass used a predeclared punctuation-only permission correction. A fourth failure was our guard misreading the plain item Check as a checkbox command. That guard was separately corrected, and one actual post-fix regression passes. This does not refresh the old rate or establish general accuracy. The planned final-source 200-workflow qualification is incomplete.

Known failures include interpreting reopen as adding a new task,changing an unrequested parent heading while missing the requested descendant change, and reporting success after a refused or partially completed operation. Review actual diffs and operation receipts on disposable notes or a version-controlled copy. A clean structural check does not prove the requested content is correct. Keep these limitations when sharing results.

Install with `pi install npm:pi-incise@0.10.0-preview.2`. Merge [the provider example](examples/mellum-models.json) into existing settings. Follow [the full setup recipe](../../MELLUM.md#pi-provider-and-launch),including the measured read/edit/write composition and excluded bash. Use `/incise-doctor` to verify the matching binary and active profile.

## SenseNova Loop 9B Q8

<a id="experimental-sensenova-loop-9b-q8"></a>

**`0.10.0-preview.1` is an experimental early preview, not a qualified beta.** It supports the exact local identity `sensenova-loop-9b-q8` with Pi SDK 1.7.0. Keep normal coding tools, project instructions and session history available. `standard` remains the package default; explicitly select `auto` or `safe-routed` for SenseNova.

```bash
pi install npm:pi-incise@0.10.0-preview.1
INCISE_PROFILE=auto INCISE_SENSENOVA_TOOL_ONLY=1 \
  pi --provider sensenova-local --model sensenova-loop-9b-q8 --thinking off
```

The strict-tool option is off by default and requires the [experimental serving runtime](#experimental-serving-runtime) below. An incompatible selected runtime aborts the eligible turn before completion transport. The package neither downloads weights nor changes server settings. Merge the packaged `examples/sensenova-models.json` into your provider configuration without replacing other providers. Use the exact model alias, a 131072-token context, 4096 output tokens, temperature 1, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, presence penalty 0 and disabled parallel calls. Disable template thinking explicitly; native reasoning-effort settings are unsupported by this server. Start a fresh session and run `/incise-doctor` after upgrading.

Prepared actions resolve their target before inference and can finish with a native Incise receipt. Fallback work retains actual model-written replies and disk resume. Structural writes use semantic readers and guarded input hashes, then attach a version-matched check bound to the resulting bytes. Explicit typed-value and quoted-item guards reject conflicting values without silently changing user data. Pending approval and supported no-edit/prerequisite policies block structural mutations. Unknown identities and `INCISE_MODEL_FAMILY=unknown` do not inherit this workflow.

**Reporting remains experimental.** A clean structural check does not prove content correctness. The candidate66 Hermes primary run made 37 correct edits but stopped at its 37th reply because it described deleting `draft: true` instead of the actual `draft: false`. Its prior 25-turn broader run passed. These Hermes results do not establish Pi preview accuracy; no complete 336-turn cross-host qualification or full56 latency verdict exists. A separate 20-turn Pi development screen and historical restricted Pi 0.8 qualification retain their own narrower scopes. Inspect the [current report and failures](../../bench/SENSENOVA_CROSS_HOST_20261201.md), native receipts and document diffs; do not treat free-form summaries as authoritative.

Historical Pi 0.8 passed 144/144 frozen-task workflows, including 18/18 table reads, using a restricted Incise-plus-reader composition and native executor results. That result does not qualify ordinary preview sessions, other quantizations or arbitrary tool catalogs. See its [original audit](../../bench/results/sensenova_loop_9b_q8_native_qualification_summary_v2_20261130.json).

### Experimental serving runtime

The current development measurements use llama.cpp source `c5d9ad5764cec6fc9d4db2f49bd9765fcbe66809` with the [combined named-choice and strict-output patch](../../bench/results/sensenova_tool_only_combined_patch_v1_20261203/qwen3-coder-named-choice-and-tool-only.patch). The patch corrects the Qwen3-Coder parser's named-tool filtering and adds an opt-in `incise_tool_only` grammar for one selected, argument-free action. Stock source at that commit does not enforce this mode. [Round-trip verification](../../bench/results/sensenova_tool_only_combined_patch_v1_20261203/result.json) reproduces the exact tested parser; rebuilt executable hashes depend on the toolchain.

To build the serving runtime on macOS arm64, start in an Incise source checkout, then replace `/path/to/runtime-workspace` with a separate workspace. This builds a separate executable and does not install it or edit a service configuration. The plugin archive itself does not compile or install llama.cpp.

```bash
INCISE_SOURCE="$PWD"
cd /path/to/runtime-workspace
git clone https://github.com/ggml-org/llama.cpp.git llama.cpp-incise-sensenova
cd llama.cpp-incise-sensenova
git checkout c5d9ad5764cec6fc9d4db2f49bd9765fcbe66809
git apply "$INCISE_SOURCE/bench/results/sensenova_tool_only_combined_patch_v1_20261203/qwen3-coder-named-choice-and-tool-only.patch"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON \
  -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=Apple \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF \
  -DLLAMA_BUILD_SERVER=ON -DLLAMA_OPENSSL=ON
cmake --build build --target llama-server --parallel 4
```

Run that executable with the SenseNova Loop 9B Q8_0 checkpoint, SHA-256 `8fde4d37bba2b664000e652044efb437d4decd43d996ffc3aec29fd580a2cd88`. Replace the model path. This example uses the local port in the packaged provider configuration; choose the same endpoint in the server and Pi configuration.

```bash
mkdir -p "$HOME/.cache/incise/sensenova-slots"
./build/bin/llama-server \
  -m /path/to/SenseNova-Loop-9B-Q8_0.gguf \
  --alias sensenova-loop-9b-q8 --jinja \
  --spec-type draft-mtp --spec-draft-n-max 3 \
  --ctx-size 131072 --parallel 1 --n-gpu-layers 999 \
  --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on \
  --cache-ram 8192 --temperature 1.0 --top-k 0 --top-p 0.95 --min-p 0.0 \
  -n 8192 --host 127.0.0.1 --port 8081 \
  --slot-save-path "$HOME/.cache/incise/sensenova-slots/"
```

Pi's provider example separately limits each completion to 4096 tokens and disables template thinking and parallel calls. The model alias, checkpoint, 131072-token context and recorded sampling recipe remain part of the evidence scope. The serving recipe above was exercised on the recorded macOS arm64 host; other serving platforms and quantizations have not inherited its measurements.

Set `INCISE_SENSENOVA_TOOL_ONLY=1` in Pi's process environment to opt in. It is off when unset, empty or `0`. The plugin negotiates the parser contract through read-only `/props` and `/apply-template` calls before sending an eligible action for completion; those probes generate no model response. It requires a local HTTP endpoint ending in `/v1`, verifies that strict mode preserves the normal prompt, and checks that an invalid strict request is rejected. The same server instance is rechecked before reuse. An unsupported or unavailable runtime, or one that changes during negotiation, aborts the selected turn before completion transport; the real SDK counter records that rejection with the entire file tree unchanged. It does not silently fall back to unconstrained generation. `/incise-doctor` reports profile/binary information; it is not a strict-parser capability probe.

Eligible actions have a uniquely resolved target, a complete empty argument schema and no remaining requested inspection or explanation. For contextual table follow-ups, only the preceding genuine read-only user request supplies the file/table; current-user literals supply the row and new values, and fresh Incise readers must resolve the complete action at one hash. Summaries, assistant prose, ambiguous targets, unpaired failed reads and unmet approvals do not supply edit authority. Unsupported or compound requests outside those routes retain ordinary model choice and the existing guards. User-supplied provider tool choices remain respected.

A selected action can finish through a native Incise receipt rather than a model-written summary. Other ordinary turns can still generate prose and remain subject to the model's factual limitations. Current development results include a complete twenty-turn Pi screen; they do not establish the original 336-turn cross-host release gates, arbitrary tool catalogs or general correctness of free-form narration.

## Tools

The default `standard` profile registers `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, `table_get`, `md_tables`, `md_lists`, and `md_outline`. Inspect document structure with the relevant read tool before editing, and follow the remedy in any Incise refusal. The former `measured` profile name remains an alias for `standard`.

Set `INCISE_PROFILE=safe-routed` to use guarded request routing directly, or use `auto` with a measured Gemma, MiniCPM, Ornith, or Inkling 2 Mini identity. The exact SenseNova ID uses the workflow described above. The routed profile retains standard tools as fallback. For requests it can prove unambiguous, it inspects current structure and replaces the broad surface for that turn with one small action-specific tool. Host-owned routes cover exact table reads and mutations, list relations and checkbox state, literal section insertion, append, deletion, rename, level changes and qualified body replacement, plus typed, create-only, delete, and compound frontmatter edits. Each write carries the inspected hash and permits one successful routed mutation. Ambiguous, unsupported, or structurally inconsistent requests fall back without reinterpretation.

`auto` selects once on the first model-bearing turn. Gemma, MiniCPM, Ornith, Inkling 2 Mini, and the canonical SenseNova ID use `safe-routed`; unknown identities use `standard`. `/incise-doctor` reports the requested profile, effective profile, model family, selection reason, and last route.

Set `INCISE_PROFILE=safe-small` only to reproduce the earlier experimental small-model composition. It omits generic multi-action tools and destructive section/frontmatter operations, but that older MiniCPM5 run failed its family and safety gates and has been superseded by the measured `auto` route profile.

Set `INCISE_PROFILE=minicpm-list` only to reproduce the earlier MiniCPM-specific list-addition pipeline. It supports list additions only; the general MiniCPM recommendation is now `auto`.

The version-matched native binary also contains the confirmed `incise table-delete` CLI operation for automation and direct shell use. It is not an action in the Pi `table_edit` schema: three preregistered model-facing candidates missed the required confirmation-recovery gate, so the measured standard and fallback surfaces remain unchanged.

## Experimental consensus profile

`INCISE_PROFILE=consensus` is opt-in and never selected by `auto`. It registers one tool, `markdown_edit`, and the session model only routes the user's request to it. Two independent methods then prepare the request on separate temporary copies of the file:

1. a grounded edit plan: the host reads the file with the Incise readers and asks the same model, through a grammar-constrained `response_format`, for a short plan whose targets are restricted to the document's actual headings, lists, items, table rows and frontmatter keys; and
2. the standard Incise tools, driven by the host in a short tool-call loop.

The change is saved automatically only when both methods produce byte-identical results. Otherwise nothing is saved without you: an interactive session shows each candidate diff and asks which to apply, or neither; a headless session returns the candidates and saves nothing. Questions, approval requests and read-only answers are returned without editing. `/incise-undo` restores the bytes from before the last save, if the file has not changed since.

The profile needs an OpenAI-compatible chat completions model with JSON-schema `response_format` support, such as llama.cpp's server. Each edit costs both methods' model time; in the measured run the mean was 18 seconds per request on an M4 Mac mini.

Preregistered result with Gemma 4 26B-A4B (UD-Q4_K_XL, llama.cpp, thinking off) on 90 cases written for the test and never seen during design, two seeds each ([plan](../../bench/CONSENSUS_CONFIRM_V1.md), [results](../../bench/results/consensus_confirm_v1_20261206/summary.json)): **zero incorrect documents saved**; **99 of 144 edit trials (68.8%) saved automatically, all correct**; 40 returned both candidates, 37 of which included the exact expected change; 5 saved nothing. Policy cases passed 33 of 36. On the same cases, seeds and scoring, Gemma's recommended `auto` (`safe-routed`) setup saved **46 incorrect documents** while saving 103 correct edits without asking ([comparison plan](../../bench/CONSENSUS_VS_AUTO_V1.md), [results](../../bench/results/consensus_vs_auto_v1_20261206/summary.json)); most came from requests its routes did not recognize, including edits made while answering read-only questions and frontmatter requests written as section text. This cohort differs from the older task set behind the `auto` results above. This is a single-model, headless, single-file result. The interactive choice dialog is covered by tests but was not part of the measurement, and other models need their own measurement.

`INCISE_PROFILE=plan` exposes the grounded-plan method alone. Its two preregistered runs did not meet their bar (87.9% with 9 incorrect documents, then 83.9% with 24), so it is kept only for reproduction; see [the plan v1](../../bench/PLAN_CONFIRM_V1.md) and [v2](../../bench/PLAN_CONFIRM_V2.md) preregistrations and their results.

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
