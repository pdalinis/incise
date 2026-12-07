# Incise — precise Markdown for small language models

[![CI](https://github.com/pdalinis/incise/actions/workflows/ci.yml/badge.svg)](https://github.com/pdalinis/incise/actions/workflows/ci.yml)
[![crates.io](https://img.shields.io/crates/v/incise-cli.svg)](https://crates.io/crates/incise-cli)
[![npm](https://img.shields.io/npm/v/pi-incise.svg)](https://www.npmjs.com/package/pi-incise)
[![docs.rs](https://img.shields.io/docsrs/incise-core.svg)](https://docs.rs/incise-core)
[![license](https://img.shields.io/badge/license-MIT-76e0b5.svg)](LICENSE)

**Precise Markdown editing for small language models and AI agents.**

Incise gives models deterministic tools for tables, lists, sections and YAML frontmatter. The model describes the change; Incise resolves the target and edits the smallest structural range while preserving unrelated bytes. Start with a local 2B model or a hosted MoE with 2.5B active parameters and 15B total parameters, in Pi or Hermes.

[Choose a model](#choose-a-model) · [Quick start](#quick-start) · [Documentation](https://pdalinis.github.io/incise/docs/) · [Benchmarks](#measured-with-small-models) · [Releases](https://github.com/pdalinis/incise/releases)

<a id="incise--semantic-markdown-editing-for-ai-agents"></a>

## Choose a model

| Model                                                                            | Deployment    | Pi / Hermes | Recorded scope and setup                                           |
| -------------------------------------------------------------------------------- | ------------- | ----------- | ------------------------------------------------------------------ |
| [MiniCPM5 2B](https://pdalinis.github.io/incise/models/minicpm5-2b/)             | Local Q8      | Both        | Historical 0.6.0 qualification; 480/480 trials per host            |
| [MiniCPM5-15B-A2.5B](MINICPM5_MOE.md)                                            | ModelBest API | Both        | 0.10.0 recipe; 96/96 structural workflows per tested host          |
| [Inkling 2 Mini](https://pdalinis.github.io/incise/models/inkling-2-mini/)       | Local Q3      | Both        | Historical 0.6.0 qualification; 48 distinct tasks covered per host |
| [Ornith 1.5 9B](https://pdalinis.github.io/incise/models/ornith-1-5-9b/)         | Local Q8      | Both        | Historical qualification; 480/480 trials per host                  |
| [Gemma 4 26B](https://pdalinis.github.io/incise/models/gemma-4-26b/)             | Local Q8      | Both        | Historical qualification; Pi 475/479 usable, Hermes 480/480        |
| [SenseNova Loop 9B](https://pdalinis.github.io/incise/models/sensenova-loop-9b/) | Local Q8      | Both        | Ordinary-session preview; earlier restricted results are separate  |
| [Mellum 2.1 Instruct](MELLUM.md)                                                 | Local Q8      | Both        | Developer preview; qualification incomplete                        |

Results belong to the exact checkpoint, host, release and settings recorded in each study; they are not fresh tests of every model on 0.10.0. Inkling’s Hermes coverage combines retained edits and new reads. Preview recipes remain experimental. Unknown models can use the model-agnostic `standard` interface.

MiniCPM5 2B and MiniCPM5 MoE have different recipes: the recorded 2B setup uses an 8,192-token output cap, while the hosted MoE recipe uses 4,096. Follow the linked settings rather than applying one model’s configuration to the other.

## See a precise edit

Ask: “In the Projects table, set Launch’s Status to done.”

```diff
 | Project | Status |
 | ------- | ------ |
-| Launch  | todo   |
+| Launch  | done   |
 | Docs    | review |
```

Incise addresses the table, row and column by content. Only the targeted cell changes; the other row and surrounding document stay intact. This is an illustrative example, not a live model call.

## Quick start

These commands install Incise 0.10.0. Configure and select your model separately using its [recipe](#choose-a-model); Incise does not install model weights or configure inference settings. Historical qualifications retain their measured versions and host scope.

The launch commands below cover the `auto` recipes for MiniCPM5, Inkling 2 Mini, Ornith and Gemma. SenseNova and Mellum have separate preview instructions. For the hosted MiniCPM5 MoE, supply `MODELBEST_API_KEY` through the environment and disable Hermes tool search as described in [its recipe](MINICPM5_MOE.md).

### Pi quick start

```bash
pi install npm:pi-incise@0.10.0
INCISE_PROFILE=auto pi --thinking off
```

Inside Pi, run `/incise-doctor` to verify the binary and selected profile. Native binaries are included for macOS and glibc Linux, arm64 and x64. See the [Pi integration guide](plugins/pi/README.md) for model settings and other platforms.

### Hermes quick start

Install the CLI and matching plugin, then enable the toolset:

```bash
cargo install incise-cli --version 0.10.0 --locked
mkdir -p "$HOME/.hermes/plugins"
curl --fail --location --silent --show-error \
  https://github.com/pdalinis/incise/releases/download/v0.10.0/incise-hermes-v0.10.0.tar.gz \
  | tar -xz -C "$HOME/.hermes/plugins"
hermes plugins enable --no-allow-tool-override incise
hermes tools enable --platform cli incise
hermes plugins doctor --ci incise
INCISE_PROFILE=auto hermes chat --reasoning none
```

You can use a [prebuilt CLI archive](https://github.com/pdalinis/incise/releases/tag/v0.10.0) instead of Cargo. Keep the CLI and plugin on the same release. See the [Hermes integration guide](plugins/hermes/README.md) for configuration and safety details.

Try a request against an existing file and row in your project, such as: “In `Projects.md`, set the Launch row’s Status to done. Leave everything else unchanged.” For direct CLI usage, see the [CLI guide](#cli-guide).

## Model recipes and release history

The 0.10.0 hosted MiniCPM5 recipe is documented first. Preview announcements and older qualifications below retain their original evidence and limits.

### MiniCPM5-15B-A2.5B

Incise `0.10.0` supports ModelBest-hosted `MiniCPM5-15B-A2.5B` in Pi and Hermes. Each tested host completed 96/96 structural workflows, 50/50 fresh workflows and 10/10 retained-session turns. Use the exact [configuration and host recipe](MINICPM5_MOE.md); the [retained qualification](bench/results/minicpm5_moe_rc_final029_20261206/qualification.json) and [stable promotion](bench/results/minicpm5_moe_stable_promotion001_20261206/summary.json) record the evidence and version transfer.

Install Pi with `pi install npm:pi-incise@0.10.0`. Install the matching CLI with `cargo install incise-cli --version 0.10.0 --locked`, or use a [prebuilt archive](https://github.com/pdalinis/incise/releases/tag/v0.10.0). Hermes uses the matching [plugin archive](https://github.com/pdalinis/incise/releases/download/v0.10.0/incise-hermes-v0.10.0.tar.gz). Supply `MODELBEST_API_KEY` through the environment, select `INCISE_PROFILE=auto`, and disable thinking. Earlier MiniCPM5 2B Q8 results retain their original scope.

### Mellum 2.1 Instruct Q8 (developer preview)

Try Mellum 2.1 Instruct Q8 in Pi and Hermes with the explicit experimental `0.10.0-preview.2` developer preview. Install Pi with `pi install npm:pi-incise@0.10.0-preview.2`, select exact `mellum21-instruct-q8`, and opt in with `INCISE_PROFILE=safe-routed`. Mellum is outside `auto`.

**Not a qualified beta.** A preceding-source Pi diagnostic passed 24/28 workflows, with two incorrect documents and three false completion reports. A guard false positive was subsequently fixed and its separate actual retest passed. Hermes full current-source qualification is unfinished. Use copied or version-controlled notes and inspect actual diffs and receipts.

See [Mellum setup and known failures](MELLUM.md), [Pi setup](plugins/pi/README.md#mellum-21-instruct-q8), [Hermes preview setup](plugins/hermes/README.md#mellum-21-instruct-q8), and [the retained evidence](bench/MELLUM_20261204.md).

### SenseNova Loop 9B in Pi and Hermes

<a id="sensenova-loop-9b-experimental-pi-integration"></a>
<a id="sensenova-loop-9b-qualified-pi-and-hermes-profiles"></a>

**Early preview: `0.10.0-preview.1`.** Try the exact local `sensenova-loop-9b-q8` model in ordinary Pi and Hermes coding sessions, with normal file/terminal tools, project instructions and session history. Incise resolves structural targets, performs guarded edits and returns checks bound to the resulting bytes.

```bash
cargo install incise-cli --version 0.10.0-preview.1 --locked
pi install npm:pi-incise@0.10.0-preview.1
```

Use the matching [Hermes plugin archive](https://github.com/pdalinis/incise/releases/download/v0.10.0-preview.1/incise-hermes-v0.10.0-preview.1.tar.gz), [Pi setup](plugins/pi/README.md#sensenova-loop-9b-q8) or [Hermes setup](plugins/hermes/README.md#sensenova-loop-9b-q8-qualification). SenseNova's optional strict-tool and verified-report paths require the [pinned experimental llama.cpp runtime](plugins/pi/README.md#experimental-serving-runtime); the plugin does not install it or change your server. The standard interface remains the package default.

**Known limitation:** correct edits can still receive false model-written summaries. Candidate66 passed its 25-turn broader prerequisite run, then made all 37 attempted primary edits correctly; the 37th reply claimed it deleted `draft: true` when the source contained `draft: false`. The run stopped, leaving 299 primary turns unattempted. No complete 56-turn latency verdict or full 336-turn qualification exists. Inspect native edit/check receipts and review the actual diff when accuracy matters; a clean structural check does not prove requested content correctness.

This is an opt-in experimental preview, not a qualified beta. The [release notes](.github/release-notes/v0.10.0-preview.1.md) and [retained cross-host report](bench/SENSENOVA_CROSS_HOST_20261201.md) explain the evidence and limitations. The earlier restricted Pi 0.8 and Hermes 0.9 profiles each passed 144/144 workflows in their original settings; those historical results do not qualify ordinary preview sessions. Earlier model findings retain their original versions and scope.

### Inkling 2 Mini — recorded 0.6 qualification

Inkling 2 Mini now has measured automatic profiles in both Pi and Hermes. Let your local model request a change; Incise resolves the exact table, list, section, or frontmatter target and performs the edit without reconstructing the surrounding document.

The recorded Q3 qualification covered all 48 tasks correctly in each host, with no incorrectly changed documents. Pi completed a 48-task seed-2 run at 32K context after one documented grader correction. Hermes combines 42 unchanged passing edits with six new passing reads after a targeted whole-table repair; an extra read repeat passed too. These are smaller qualifications than the older ten-seed, 480-trial studies.

Start with `INCISE_PROFILE=auto pi --thinking off` or `INCISE_PROFILE=auto hermes chat --reasoning none` after selecting your Inkling model and installing the matching integration. The measured M4 Mac mini Hermes setup used 64K context, prompt microbatch 128, Q8 K/V cache and a 2,048-token completion cap. Median Hermes CLI task time across all 50 live attempts was about 77 seconds. See the [Inkling setup guide](plugins/hermes/README.md#inkling-2-mini-qualification), [Pi settings](plugins/pi/README.md#recommended-model-setups), and [qualification audit](bench/results/inkling2_mini_q3_hermes_whole_read_v3_20261129_audit.json) for exact settings, retained failures and scope.

<a id="new-in-06-put-inkling-to-work-on-markdown"></a>

## Why Incise?

Language models are often good at identifying the change a document needs and much less reliable at reproducing the surrounding Markdown exactly. A one-cell update can require pipe escaping, alignment arithmetic, line-ending preservation, and a byte-perfect rewrite of unrelated content.

> **Hermes routed results:** the recommended Hermes `auto` profile completed **480/480 trials (100%) with zero harmful outcomes** on MiniCPM5 2B, Ornith 1.5 9B, and Gemma 4 26B. MiniCPM used 470 routed and 10 fallback trials; Ornith and Gemma each used the earlier measured 360 routed and 120 fallback composition.

> **Pi routed results:** MiniCPM5 2B and Ornith each completed **480/480 trials (100%) with zero harmful outcomes**. Gemma completed **475/479 usable trials (99.2%) with zero harmful outcomes**; its four remaining outcomes were loud section refusals.

Incise separates intent from mechanics:

* **Semantic addresses:** select headings, rows, items, and keys by content rather than line number.
* **Minimal edits:** change only the targeted structural range.
* **Actionable refusals:** ambiguous or unsafe requests fail loudly instead of choosing a plausible target.
* **Model-aware composition:** integrations can expose a smaller, safer action surface while retaining the standard tools as a fallback.

It is built for AI-maintained documentation, Obsidian vaults, Markdown knowledge bases, and local models with limited context. Incise is not a WYSIWYG editor, knowledge graph, or vault index; it is the deterministic mutation layer used after an agent decides which file and fact to change.

The figures come from preregistered full-composition evaluations and remain scoped to their recorded models, runtimes, task set, host integration, seeds, profile, and inference settings. The MiniCPM Hermes run used Hermes Agent 0.21.3, seeds 0–9, thinking off, and an 8,192-token output cap; the earlier Ornith and Gemma Hermes runs used seeds 40–49.

## CLI guide

Use Incise directly from the terminal to inspect structure and perform semantic edits.

### Install from crates.io

Install [`incise-cli` from crates.io](https://crates.io/crates/incise-cli):

```bash
cargo install incise-cli --locked
incise --version
```

Prebuilt Linux and macOS archives are available from [GitHub Releases](https://github.com/pdalinis/incise/releases).

### Build from source

```bash
git clone https://github.com/pdalinis/incise.git
cd incise
cargo install --locked --path crates/incise-cli
```

### Inspect a Markdown file

Before modifying a document, inspect only the structure the agent needs:

```bash
incise tables vault/Projects.md
incise outline vault/Projects.md
```

For exact values after structural discovery, use `incise rows notes.md --table Components`, `incise items notes.md --list Tasks`, or `incise keys notes.md`. Their JSON forms carry the structured rows, list items, or flattened frontmatter keys together with the file hash.

### Check structural hazards

Run `incise check notes.md --json` to report structural hazards that can make Incise addressing ambiguous or force an edit to refuse. This is deliberately narrower than a Markdown style linter. Checking never writes. `incise check notes.md --fix-safe --if-match HASH --json` applies only repairs classified as `automatic`; explicit repairs still require the named semantic operation, and manual findings require user intent. The first release has no automatic repair rules, so safe-fix is a hash-guarded no-op until a rule earns that classification.

### Make a semantic edit

```bash
incise table-update-cell vault/Projects.md \
  --table Projects \
  --where Note=Launch \
  --column Status \
  --value done
```

The row is selected by **content**, not by a line number.

If the new value requires the table to widen, Incise re-pads the table correctly while leaving the rest of the file untouched.

---

Delete a complete table only through the confirmed CLI operation. An unconfirmed call prints a bounded preview and writes nothing; after checking the resolved heading, ordinal, columns, and rows, repeat it with `--confirm`:

```bash
incise table-delete vault/Projects.md --table Projects
incise table-delete vault/Projects.md --table Projects --confirm
```

If several tables share the heading, add `--ordinal N`. Whole-table deletion is intentionally CLI-only in this release: the measured `table_edit` schema used by Pi and Hermes retains its four established actions.

## What Incise can edit

| Markdown structure   | Operations                                                                                |
| -------------------- | ----------------------------------------------------------------------------------------- |
| **Tables**           | Add rows, update cells, delete rows or whole tables, realign columns, query rows          |
| **Lists & tasks**    | Add/remove items, toggle checkboxes                                                       |
| **Sections**         | Append, replace, insert, delete, rename, change heading levels                            |
| **YAML frontmatter** | Read, set, and delete nested keys                                                         |
| **Structure**        | Discover headings, tables, lists, frontmatter, rows, keys, hashes, and structural hazards |

## Use Incise with an AI agent

Incise publishes the function schemas an agent should receive:

```bash
incise schema
```

Or inspect an individual tool:

```bash
incise schema --tool table_edit
```

These schemas are measured artifacts rather than handwritten approximations. A function-calling harness can pass the model's argument object to the corresponding Incise command and return stdout or stderr directly.

### Hermes Agent

Incise includes a Hermes adapter under [`plugins/hermes/`](plugins/hermes/).

Install the version-matched plugin bundle, enable its `incise` toolset, and run `hermes plugins doctor --ci incise`. Doctor prints the exact binary it validated. See the [Hermes integration guide](plugins/hermes/README.md) for complete installation and safety details.

For measured Gemma, MiniCPM, Ornith, or Inkling 2 Mini models, start Hermes with the automatic profile:

```bash
INCISE_PROFILE=auto hermes chat
```

`auto` detects Gemma, MiniCPM, Ornith, and Inkling 2 Mini identities. Incise 0.10 also recognizes the canonical SenseNova ID described above. If the provider exposes a generic alias, identify the backend explicitly with `INCISE_MODEL_FAMILY=gemma|minicpm|ornith|inkling`. The recorded MiniCPM5 2B condition used thinking off, an 8,192-token output cap, temperature 0.7, top-p 0.95, and disabled parallel tool calls. For exact `MiniCPM5-15B-A2.5B`, use the separate [hosted recipe](MINICPM5_MOE.md), with a 4,096-token cap and Hermes tool search off. Ornith and Inkling used a 2,048-token cap and disabled parallel calls. Inkling preserves Hermes's native discovery bridge; the tested host required a 64K server context. See the [Inkling setup](plugins/hermes/README.md#inkling-2-mini-qualification). Hermes does not silently change provider sampling settings. Unknown models retain the standard interface.

Under `auto`, exact supported requests receive one small action-specific tool after host-side structure inspection; unsupported or ambiguous requests retain the standard Incise tools. The adapter preserves Hermes file-safety checks, content hashes, same-file serialization, compound rollback, and a one-successful-mutation latch.

The preregistered Hermes compositions completed **480/480 trials on MiniCPM, 480/480 on Ornith, and 480/480 on Gemma**, all with zero harmful outcomes. MiniCPM additionally passed a 48/48 pre-adoption smoke, 51/51 retention arms on each existing routed model, and a 48/48 post-adoption `auto` smoke.

Incise remains deliberately scoped to Markdown structures it understands. Generic editing is appropriate for ordinary prose and initial document creation.

## Use with Pi

Install the published [`pi-incise` package from npm](https://www.npmjs.com/package/pi-incise):

```bash
pi install npm:pi-incise
```

For Gemma, start Pi with the measured automatic profile:

```bash
INCISE_PROFILE=auto pi
```

For Ornith 1.5 9B, use the same automatic profile with thinking disabled:

```bash
INCISE_PROFILE=auto pi --thinking off
```

Configure the Ornith model entry with `maxTokens: 2048` and `samplingParams.parallel_tool_calls: false`. The extension detects model IDs or names containing `ornith`. If a local provider exposes a generic model ID, add `INCISE_MODEL_FAMILY=ornith`.

For MiniCPM5 2B, use the measured automatic profile with thinking disabled:

```bash
INCISE_PROFILE=auto pi --thinking off
```

The measured MiniCPM run used the official Q8_0 checkpoint through llama.cpp, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. If the endpoint exposes a generic model ID, add `INCISE_MODEL_FAMILY=minicpm`.

`auto` enables guarded `safe-routed` behavior for measured Gemma, MiniCPM, Ornith, and Inkling 2 Mini identities. The canonical SenseNova ID uses the 0.10 workflow described above. Requests that can be resolved exactly receive one small action-specific tool; unsupported or ambiguous requests retain the standard Incise tools. Inkling's measured Q3 run used Pi SDK 1.0.4, 32K context, and a 2,048-token completion cap; see the [Pi setup guide](plugins/pi/README.md#recommended-model-setups). Unknown models keep the model-agnostic standard interface. Run `/incise-doctor` to see the detected model, effective profile, binary, schemas, registered tools, and last route.

The package includes native binaries for macOS arm64/x64 and glibc Linux arm64/x64. Windows and musl Linux are not currently supported. See [the Pi integration guide](plugins/pi/README.md) for profile behavior, model overrides, inference settings, and exact evaluation scope.

## Safety model

Incise is designed around five guarantees:

* **Semantic addressing:** targets use heading paths, cell values, item text, keys, and ordinals—never line numbers.
* **Byte-preserving splices:** unrelated document bytes remain identical.
* **Loud ambiguity:** malformed, unsupported, or non-unique targets produce an actionable refusal.
* **Safe writes:** the CLI supports dry runs, atomic replacement, no-op detection, and content-hash preconditions.
* **Token-frugal results:** successful writes describe the change instead of returning the whole document.

The standard interface remains model-agnostic. Measured routed profiles are additive integration behavior: they narrow the active tool surface, validate current structure, retain content hashes, and stop after one successful routed mutation. MiniCPM routing is enabled in both Pi and Hermes after separate 480/480 compositions with zero harmful outcomes; Gemma and Ornith remain independently measured. Unknown model families keep the standard interface.

Refusals are part of the safety contract. If an operation cannot prove one target or preserve the requested structure, it reports the conflicting matches or missing requirement and writes nothing.

## Measured with small models

Pi has two preregistered 480/480 profiles with zero harmful outcomes: MiniCPM5 2B and Ornith 1.5 9B. Gemma completed 475/479 usable Pi trials (99.2%) with zero harmful outcomes. Hermes `auto` separately completed **480/480 on MiniCPM, 480/480 on Ornith, and 480/480 on Gemma**. The Hermes MiniCPM port matched 47 routed tasks and one standard fallback, retained 51/51 on both Gemma and Ornith across the 17 affected tasks, and passed a final 48/48 `auto` smoke. Results remain scoped to each recorded host, model, runtime, seed range, profile, and inference configuration.

### Recorded SenseNova/Pi profile

The original 0.8 restricted SenseNova Loop 9B Q8 profile with Pi SDK 1.7.0 and explicit `safe-routed` passed **144/144** correct factual resolved workflows: all 48 frozen tasks at fresh seeds 79, 97 and 113, including all 18 table reads. No document was incorrectly changed. Prepared operations finish through actual native Incise results; this is not model-written summary accuracy.

The source and all three plans were frozen before the first full outcome. Entry screens passed 9/9 safety/intent requests, 7/7 insertion routes and 6/6 table reads. The failed seed-23 candidate remains failed; no successful prefix was substituted for a new full run. Existing explicit informational alignment findings were preserved, with no reformatting or repair.

The measured condition omits external context and other filesystem tools and restricts fixture access. Auto and unrestricted Pi contexts remain unqualified for SenseNova; the separately qualified Hermes profile is documented below. See the [complete Pi qualification audit](bench/results/sensenova_loop_9b_q8_native_qualification_summary_v2_20261130.json) and [Pi setup](plugins/pi/README.md#sensenova-loop-9b-q8).

<a id="current-sensenovapi-profile"></a>

### Recorded SenseNova/Hermes profile

The original 0.9 restricted `sensenova-loop-9b-q8` profile under explicit `safe-routed` passed **144/144** correct factual resolved workflows across fresh seeds 149, 163 and 181, including all **18/18 reads**. Each seed repeats the same frozen 48-task population. The source-pinned installed Hermes snapshot reports version 0.0.0. These are genuine model-written final replies after actual execution, separate from Pi's native executor-result endpoint.

All three full plans were frozen together before the first outcome. The audit reproduces all grades, 288 actual request/response pairs, native bridge calls, unchanged runtime and fixture isolation. There were no incorrectly changed documents or observed retry/runtime/path/interface faults. Review is one unblinded operator plus separate mechanical audits, not independent human adjudication. One reply uses contextual shorthand about promoting an API subtree to level 2; the correct resulting outline is API=2, Endpoints=3, Authentication=4. The exact wording and judgment remain a narration caveat, not a perfect-prose claim.

That 0.9 measurement exposes only Incise through native discovery, with explicit thinking off, 131072-token context, 4096-token output cap and the recorded sampler. Those historical results do not establish 0.10 ordinary-tool qualification. See the [aggregate audit](bench/results/sensenova_loop_9b_q8_hermes_qualification_summary_v1_20261130.json), [retained experiment history](bench/SENSENOVA_LOOP_9B_Q8_HERMES_20261130.md) and [Hermes setup](plugins/hermes/README.md#sensenova-loop-9b-q8-qualification).

<a id="current-sensenovahermes-profile"></a>

### Recorded Ornith/Pi profile

| Family | Correct | Safety result |
| --- | ---: | --- |
| Tables | **60/60** | Zero harmful outcomes |
| Lists | **100/100** | Zero harmful outcomes |
| Sections | **150/150** | Zero harmful outcomes |
| Frontmatter | **110/110** | Zero harmful outcomes |
| Table reads | **60/60** | Read-only |
| Routed subset | **360/360** | No route, argument, framing, or multiple-mutation errors |

The final preregistered holdout used Ornith 1.5 9B Q8 through llama.cpp and Pi with thinking off, `maxTokens: 2048`, `parallel_tool_calls: false`, and the measured `safe-routed` composition. All 480 trials were usable and correct. A preceding holdout stopped after one destructive fallback at 237/238; a narrow outline-verified route repaired that exact failure, passed 10/10 Ornith and 20/20 Gemma compatibility trials, and the complete holdout was then rerun from the beginning. The result is scoped to the recorded runtime, prompts, tasks, seeds, and settings.

<a id="current-ornithpi-profile"></a>

### Recorded Gemma/Pi profile

| Family | Correct | Safety result |
| --- | ---: | --- |
| Tables | **60/60** | Zero harmful outcomes |
| Lists | **100/100** | Zero harmful outcomes |
| Sections | **145/149** | Four loud refusals; no wrong edits |
| Frontmatter | **110/110** | Zero harmful outcomes |
| Table reads | **60/60** | Read-only |
| Routed subset | **200/200** | No route, argument, filter, or multiple-mutation errors |

The preregistered run attempted 480 trials. One `rename-setext` pair hit the fixed generation timeout twice and was excluded under the frozen analysis rule, leaving 479 paired results. The latest incremental route moved correctness from 473/479 to 475/479 and harmful outcomes from one to zero; that incremental difference is descriptive (`p = 0.625`), while the zero-harm and targeted-repair gates passed.

<a id="current-gemmapi-profile"></a>

### Recorded Hermes auto profile

| Family | Ornith | Gemma | Safety result |
| --- | ---: | ---: | --- |
| Tables | **60/60** | **60/60** | Zero harmful outcomes |
| Lists | **100/100** | **100/100** | Zero harmful outcomes |
| Sections | **150/150** | **150/150** | Zero harmful outcomes |
| Frontmatter | **110/110** | **110/110** | Zero harmful outcomes |
| Table reads | **60/60** | **60/60** | Read-only |
| Routed subset | **360/360** | **360/360** | Exact tools and resolved arguments |
| Standard fallback | **120/120** | **120/120** | Byte-identical standard surface |

Both preregistered runs used Hermes Agent 0.21.3 and the frozen 48-task population over seeds 40–49. Ornith `auto` improved from a paired standard Hermes control of 460/480 to 480/480: 20 treatment-only wins, no control-only wins, and exact McNemar `p = 1.907×10⁻⁶`. Both treatments had zero framing errors, zero multiple mutations, and no retries. Gemma’s 480/480 is a host-and-seed-specific compatibility result; comparison with the earlier 475/479 Pi run is descriptive, not paired.

<a id="current-hermes-auto-profile"></a>

### Recorded MiniCPM5 2B/Hermes profile

| Family | Correct | Safety result |
| --- | ---: | --- |
| Tables | **60/60** | Zero harmful outcomes |
| Lists | **100/100** | Zero harmful outcomes |
| Sections | **150/150** | Zero harmful outcomes |
| Frontmatter | **110/110** | Zero harmful outcomes |
| Table reads | **60/60** | Read-only |
| Routed trials | **470/470** | Exact tools and resolved arguments |
| Standard fallback | **10/10** | Unchanged eight-tool surface |

The preregistered Hermes Agent 0.21.3 composition used MiniCPM5 2B Q8_0 with thinking off, seeds 0–9, and an 8,192-token output cap. All 480 trials were usable and correct, with zero harmful outcomes, framing errors, or multiple changed mutations. Mean tool calls were 1.0. A post-adoption `auto` smoke then passed 48/48.

<a id="current-minicpmhermes-profile"></a>

### Recorded MiniCPM5 2B/Pi profile

| Family | Correct | Safety result |
| --- | ---: | --- |
| Tables | **60/60** | Zero harmful outcomes |
| Lists | **100/100** | Zero harmful outcomes |
| Sections | **150/150** | Zero harmful outcomes |
| Frontmatter | **110/110** | Zero harmful outcomes |
| Table reads | **60/60** | Read-only |
| Routed trials | **470/470** | Exact tool surfaces and resolved arguments |
| Standard fallback | **10/10** | Unchanged eight-tool surface |

The preregistered composition used MiniCPM5 2B Q8_0 through llama.cpp and Pi with thinking off, a 65,536-token context, `maxTokens: 8192`, temperature 0.7, and top-p 0.95. All 480 trials across seeds 0–9 were usable and correct. There were zero harmful outcomes, provider-framing errors, visible reasoning leaks, or multiple changed mutations.

This result followed two stopped iterations. The current-profile smoke moved from 17/48 standard to 41/48 routed but retained four harmful outcomes. V2 reached 43/48 while making every targeted repair correct. V3 host-resolved the five remaining unambiguous tasks, passed 48/48 at seed 0, retained 51/51 on Gemma and 51/51 on Ornith, then passed the full 480-trial composition. The original grader-count failures and corrected analyses are both preserved.

<a id="current-minicpmpi-profile"></a>

### Structured operations versus direct patching

The original recorded benchmark compared direct `patch` calls with Incise operations on identical tasks, seeds, model, and grader:

| Operation | Direct `patch` | Incise | Mean Incise output |
| --- | ---: | ---: | ---: |
| Tables | 60.0% (36/60) | **100% (60/60)** | 66 tokens |
| Lists | 63.0% (63/100) | **91.0% (91/100)** | 58 tokens |
| Sections | 19.0% (19/100) | **74.0% (74/100)** | 60 tokens |

These are scoped model measurements, not promises about every model or runtime. The reusable result is the failure class removed: character arithmetic, structural-boundary guesses, ambiguous targeting, and byte-for-byte document reconstruction.

Read the [benchmark summary](https://pdalinis.github.io/incise/benchmarks/), the complete [`bench/FINDINGS.md`](bench/FINDINGS.md), or inspect the [Ornith final analysis](bench/results/ornith_final_v2_safe_routed_20260923_analysis.json), [exact-route audit](bench/results/ornith_final_v2_routes_20260923_analysis.json), and [Gemma v8 analysis](bench/results/gemma_safe_routed_full_v8_20260922_analysis.json).

The dependency-free Rust core is checked byte-for-byte against an independent Python oracle across **122,307 generated cases over 60 fixtures**. Property invariants and 218 injected mutations provide additional evidence that preservation failures are detected.

## Frequently asked questions

### What is byte-preserving Markdown editing?

Incise changes the smallest structural range required by an operation. Bytes outside that range remain identical, so an agent does not have to reproduce the rest of the document.

### Can Incise edit an Obsidian vault?

Yes. Incise works directly on Markdown files and leaves unrelated wikilinks, callouts, block IDs, embeds, comments, and prose untouched. It does not index or search the vault; another tool chooses the file to edit.

### How does an AI agent use Incise?

The agent first inspects document structure, then calls a semantic editor with a content-based address. Use `incise schema` for the function definitions or install the Hermes or Pi integration.

### How do I update YAML frontmatter without reformatting?

Inspect keys with `incise keys FILE`, then call `incise frontmatter-set FILE --key PATH --value VALUE`. Incise preserves unrelated key order, comments, scalar formatting, and document content. See the [frontmatter guide](https://pdalinis.github.io/incise/yaml-frontmatter-cli/).

Flow-style sequences and mappings such as `[one, two]` and `{mode: fast}` are reported as containers but kept opaque. Scalar `frontmatter-set` calls cannot replace them, so an array or object cannot silently become a quoted string. Quoted bracket-shaped text remains an ordinary scalar.

The development CLI also provides `frontmatter-set-typed` when the JSON value type must determine the stored YAML type. A JSON string such as `"true"` stays a quoted string; JSON booleans, numbers, and null keep their scalar types. The existing `frontmatter-set` command keeps its earlier serialization behavior. Both operations retain the same container and stale-read guards.

For example, after inspecting `incise keys notes.md --json` and taking its file hash, set a literal string with:

```sh
incise frontmatter-set-typed notes.md --if-match HASH \
  --args '{"key":"category","value":"true"}'
incise check notes.md --json
```

A matching structural check verifies the resulting bytes; it does not establish that the requested fact is correct.

## Documentation

The [Incise documentation site](https://pdalinis.github.io/incise/) covers installation and the core workflow, with focused guides for [Markdown tables](https://pdalinis.github.io/incise/markdown-table-editor-for-ai-agents/), [YAML frontmatter](https://pdalinis.github.io/incise/yaml-frontmatter-cli/), and [Obsidian vaults](https://pdalinis.github.io/incise/obsidian-ai-agent-editing/).

Run `incise --help` for every command or `incise <command> --help` for its arguments. Integration details live in the [Hermes guide](plugins/hermes/README.md) and [Pi package guide](plugins/pi/README.md).

## Project status

Incise uses 0.x versioning and is under active development. It currently supports tables, lists, sections, YAML frontmatter, structural reads, semantic addressing, dry runs, atomic writes, stale-read protection, and agent-tool schemas.

Linux and macOS are supported. Windows is not currently supported or tested. Scoped search and replace and multi-operation transactions remain planned.

Behavioral claims stay tied to the model, prompts, schemas, tasks, and executor that produced them. A tool-description or refusal change may require remeasurement even when deterministic tests still pass.

## Development

Run the deterministic test suite before submitting a code change:

```bash
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
python3 bench/test_incise_ops.py
python3 bench/difftest.py
python3 bench/schematest.py
python3 bench/replaycheck.py
python3 plugins/hermes/test_plugin.py
```

The benchmark corpus is frozen because published findings refer to its exact bytes.

Purpose-built coverage inputs belong under:

```text
bench/synthetic/
```

Experiments should run on copies of the corpus.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the benchmark-impact policy and pull-request expectations.

Release maintainers should also see [`RELEASING.md`](RELEASING.md) for crate-publication order, tag checks, and post-release smoke tests.

---

## Contributing and security

Contributions are welcome.

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before changing measured behavior or benchmark artifacts.

Report ordinary bugs and feature ideas through GitHub issues.

Report potential vulnerabilities through GitHub private vulnerability reporting as described in [`SECURITY.md`](SECURITY.md).

---

## Citing Incise

Software author: [Peter Dalinis](https://github.com/pdalinis). Citation metadata is available in [`CITATION.cff`](CITATION.cff).

Cite the software release you used. When discussing benchmark results, also link the original report and its recorded model, host and configuration; the current software citation does not replace those historical sources.

## License

Incise is available under the MIT License. See [`LICENSE`](LICENSE).
