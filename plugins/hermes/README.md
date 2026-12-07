# Incise for Hermes

This plugin gives Hermes Agent a model-agnostic eight-tool Markdown interface plus guarded request routing for measured Gemma, MiniCPM, Ornith, and Inkling 2 Mini models, and the canonical SenseNova Loop 9B Q8 workflow under `auto` in 0.10. Models can inspect and edit tables, lists, sections, and YAML frontmatter without reconstructing the surrounding document.

The adapter keeps Markdown semantics in the `incise` binary. Hermes owns tool registration, model-request narrowing, filesystem policy, same-file serialization, rollback, and the one-successful-mutation turn guard.

## MiniCPM5-15B-A2.5B

Use the `0.10.0` CLI and [matching Hermes bundle](https://github.com/pdalinis/incise/releases/download/v0.10.0/incise-hermes-v0.10.0.tar.gz), following the installation steps below. Set `INCISE_BIN` when selecting an extracted CLI binary. Merge [the ModelBest example](examples/minicpm5-moe-models.json) into your existing configuration and set `MODELBEST_API_KEY`. Select exact `MiniCPM5-15B-A2.5B`, provider `modelbest`, and `INCISE_PROFILE=auto`. Keep thinking disabled and set `tools.tool_search.enabled` to `off` for the measured eager-schema recipe.

The installed Hermes CLI `0.23.6+1.g7decb5e` checkout (`local/gemma-tooling-v5`) completed 96/96 structural workflows, 50/50 fresh workflows and 10/10 retained-session turns during RC qualification. Stable promotion retains that measured host scope and runtime code. Native discovery bridge compatibility has unit coverage separate from the eager recipe’s live qualification. See [setup, evidence and limits](../../MINICPM5_MOE.md).

This hosted recipe uses 131072 context tokens, a 4096-token output cap, temperature 1.0, top-p 0.95 and disabled parallel calls. Its 2.5B active parameters are part of a 15B-total MoE; it is distinct from the local MiniCPM5 2B Q8 recipe and its 8192-token output cap.

## Requirements

Hermes Agent 0.21.3 or newer is required. Incise currently supports Linux and macOS; Windows is not supported or tested.

The plugin has no Python package dependencies, but it requires an `incise` binary from the same release or checkout. Keeping the plugin and CLI together prevents tool schemas and executable behavior from drifting.

## Installation

Install the CLI and plugin from the same Incise release so their schemas and behavior stay in sync.

**1. Install the CLI.**

```bash
cargo install incise-cli --locked
incise --version
```

Ensure the Cargo bin directory is on `PATH`, normally `$HOME/.cargo/bin`. Alternatively, set `INCISE_BIN` to an absolute binary path in the environment that launches Hermes. Prebuilt Linux and macOS binaries are also available from [GitHub Releases](https://github.com/pdalinis/incise/releases).

**2. Install the matching Hermes plugin bundle.**

```bash
release="v$(incise --version | awk '{print $2}')"
mkdir -p "$HOME/.hermes/plugins"
curl --fail --location --silent --show-error \
  "https://github.com/pdalinis/incise/releases/download/$release/incise-hermes-$release.tar.gz" \
  | tar -xz -C "$HOME/.hermes/plugins"
```

The archive creates `$HOME/.hermes/plugins/incise`; that directory must be named `incise`.

**3. Enable the plugin and its CLI toolset.**

```bash
hermes plugins enable --no-allow-tool-override incise
hermes tools enable --platform cli incise
```

**4. Select the measured automatic profile.**

```bash
INCISE_PROFILE=auto hermes chat
```

`auto` recognizes model IDs or names containing `gemma`, `minicpm`, or `ornith`, Inkling 2 Mini identities, and the exact SenseNova ID documented below. For a generic provider alias, set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, or `INCISE_MODEL_FAMILY=inkling`. Other Inkling generations remain unknown, as do other unrecognized families; they retain the standard eight-tool interface. Renamed SenseNova IDs do not inherit its canonical workflow. The measured MiniCPM condition used thinking off, an 8,192-token output cap, temperature 0.7, top-p 0.95, and disabled parallel tool calls; Ornith used thinking off, a 2,048-token cap, and disabled parallel calls. The plugin does not silently alter provider sampling settings.

Use `INCISE_PROFILE=standard` to force the model-agnostic composition, or `INCISE_PROFILE=safe-routed` for controlled evaluation regardless of detected identity.

**5. Verify the installation.**

```bash
hermes plugins list --plain --no-bundled
hermes tools list --platform cli
hermes plugins doctor --ci incise
```

Doctor should show `incise` enabled and print the exact binary it validated. The ordinary catalog has eight tools for `standard`, twelve for `safe-small`, or twenty-eight for `auto`/`safe-routed`, plus the opt-in `md_check` handler; middleware selects the guarded binding before inference. Inkling's native discovery transport retains the three Hermes bridge schemas.

## Tools exposed

**Standard structural reads.** `md_outline` lists headings, `md_tables` lists tables and their ordinals, `md_lists` summarizes lists, and `table_get` returns rows from one addressed table. Read results include a content hash for stale-read protection.

**Standard semantic edits.** `table_edit`, `list_edit`, `section_edit`, and `frontmatter_edit` expose the measured model-agnostic schemas. They address content by heading, cell value, item text, key, and ordinal rather than by line number.

**Guarded routing.** With `INCISE_PROFILE=auto`, detected Gemma, MiniCPM, Ornith, and Inkling 2 Mini requests are inspected before inference. Exact supported requests bind one of twenty action-specific routes. Direct transport exposes that one Incise tool, with the standard eight-tool surface for unsupported or ambiguous requests. Inkling preserves Hermes's native `tool_search`, `tool_describe`, and `tool_call` schemas and invokes the selected route through `tool_call`; unsupported requests retain the standard catalog. Foreign tools remain available. Direct transport removes routed mutation tools after success; the Inkling bridge uses the one-success latch and a completion hint.

The plugin registers the union needed by the selected profile, but registration is not the provider-visible surface. `auto` registers the eight standard handlers and twenty route handlers, then its request hook narrows them dynamically. Ordinary paragraph edits and initial file creation still belong to general file tools.

Set `INCISE_PROFILE=safe-small` only to reproduce the earlier experimental narrow composition. The adopted MiniCPM path is `auto`, which uses guarded host-resolved routes and the standard fallback rather than exposing `safe-small` broadly.

Install the version-matched Incise CLI separately from the plugin archive to use the confirmed `incise table-delete` operation. Hermes does not expose it through `table_edit`: three preregistered model-facing candidates missed the required confirmation-recovery gate, so the measured standard and fallback tool surfaces remain unchanged.

## How it works

At registration, the plugin asks the binary for the five measured schemas: `table_edit`, `list_edit`, `section_edit`, `frontmatter_edit`, and `table_get`. It adds three narrow structural reads—`md_tables`, `md_lists`, and `md_outline`—and registers the selected profile’s handlers as the `incise` toolset.

Under `standard`, calls pass through Hermes file-safety checks to the matching Incise command. Under `auto`, a turn-start hook classifies the model family and exact user request, inspects current document structure, retains the content hash, and either selects one guarded route or records a standard fallback. A request hook then exposes the exact Incise surface for that turn while preserving unrelated tools. Route handlers ignore model-supplied structural guesses and execute only the host-resolved arguments.

The adapter does not reimplement Markdown parsing or mutation semantics. Incise performs the semantic lookup, byte-preserving splice, and atomic write. Hermes adds its native read/write policy, same-file lock, stale-read protection, compound rollback, and a one-successful-mutation latch. Successful compound results name every completed operation so reasoning models can close the turn without issuing a redundant correction.

The separate read tools are intentional. A previous combined read tool introduced an enum that models confused with edit actions, while the retired `md_rows` interface could not address repeated tables by ordinal. The detailed measurements and design history remain in [`bench/FINDINGS.md`](https://github.com/pdalinis/incise/blob/main/bench/FINDINGS.md).

## Agent guidance

Hermes will expose Incise tools when the toolset is enabled, but repository guidance helps the model choose them consistently. Add a rule like this to the relevant `AGENTS.md`:

```md
## Editing Markdown

For Markdown tables, lists, sections, and frontmatter, prefer Incise tools over
generic patch, write, or shell tools.

Inspect structure first with `md_tables`, `md_lists`, or `md_outline`. Use
`table_get` when current table rows are needed. Make changes with `table_edit`,
`list_edit`, `section_edit`, or `frontmatter_edit`.

If Incise refuses an operation, follow the remedy in its response rather than
rewriting the document. Use raw editing only for prose changes that Incise does
not represent.
```

## Structural check skill

The archive bundles and registers `incise:incise-check`. Load it through Hermes skill discovery when a user explicitly asks to validate Markdown or inspect a checker finding. During that explicit preload, request middleware exposes only a read-only `md_check` tool backed by the plugin’s binary resolver; after its report, only the named Incise semantic repair tool is added for rechecking and an authorized repair. Ordinary provider requests do not include `md_check`. The skill never turns explicit or manual findings into raw patches, remains opt-in, and is not added to Hermes’s initial available-skills prompt.

## Safety

Every path is checked through `agent.file_safety` before the binary runs, using the same read blocks, write denylist, safe-root policy, and approval checks as Hermes’s built-in file tools. If those host guards cannot be imported, the plugin fails closed and refuses all paths.

Writes targeting the same resolved file are serialized inside the Hermes process. Calls for different files may run concurrently. The CLI performs atomic replacement and stale-read protection through content hashes. After a routed compound failure, rollback restores the original bytes only when the current hash matches the last successful operation. A detected external update is preserved and the error reports partial progress; this is optimistic detection, not a cross-process transaction guarantee. After a successful prepared SenseNova mutation, the native tool hook also blocks further standard or routed Incise mutations for that turn.

Routing is additive integration behavior, not a relaxed executor contract. Every host-resolved argument still passes through Incise’s normal address, type, ambiguity, and preservation checks. Unknown model families and unsupported requests keep the standard interface.

Incise refusals are safety behavior. Follow the remedy in the returned error instead of falling back to a whole-file rewrite.

Flow-style YAML sequences and mappings are passed through as opaque containers. If a `frontmatter_edit` set call would replace one with a scalar—including a bracket-shaped string—the core refusal is returned verbatim and the file remains byte-identical. The plugin does not fall back to rewriting the document.

## Validation

The adapter passes standalone and installed-host tests for registration, provider narrowing, schema identity, foreign-tool preservation, refusals, path safety, same-file locking, stale hashes, rollback, compound result framing, every route handler, and the one-success latch. Hermes Plugin Doctor loads the plugin and its lifecycle hooks under the real host. The final deterministic parity audit matched all 48 frozen Pi decisions: 47 routes and one standard fallback, including exact tool names and host-resolved arguments.

Three preregistered full-composition runs drove Hermes Agent 0.21.3 through its real stream-JSON loop. MiniCPM5 2B Q8_0, Ornith 1.5 9B Q8, and Gemma 4 26B each completed **480/480 correct** with zero harmful outcomes, framing errors, or multiple mutations. Every family was perfect: tables 60/60, lists 100/100, sections 150/150, frontmatter 110/110, and table reads 60/60.

MiniCPM used 470 routed trials and 10 standard fallbacks over seeds 0–9. Before adoption it passed a 48/48 route smoke, while Gemma and Ornith each retained 51/51 across the 17 changed tasks; the post-adoption `auto` smoke passed 48/48. MiniCPM used thinking off and an 8,192-token output cap.

The earlier Ornith and Gemma runs each used 360 routed and 120 fallback trials over seeds 40–49. Ornith improved from a paired standard control of 460/480 to 480/480, with 20 treatment-only wins and no control-only wins (exact McNemar `p = 1.907×10⁻⁶`). Results remain scoped to the recorded models, runtime, tasks, seeds, and settings.

## Mellum 2.1 Instruct Q8

**Experimental preview.** Exact `mellum21-instruct-q8` requires explicit `INCISE_PROFILE=safe-routed` and matching `0.10.0-preview.2` CLI/plugin. Full current-source actual Mellum qualification in Hermes remains unfinished. Pi results do not qualify Hermes.

Use the matching Hermes archive from [the prerelease](https://github.com/pdalinis/incise/releases/tag/v0.10.0-preview.2),merge [the provider example](examples/mellum-models.json), and follow [the complete setup](../../MELLUM.md#hermes-provider-and-launch). Keep `INCISE_HERMES_MAX_TOKENS=2048` and `INCISE_HERMES_PARALLEL_TOOL_CALLS=false`. Run `hermes plugins doctor --ci incise` in the same environment. The plugin does not install or change your model server.

Use disposable notes or a version-controlled copy and inspect actual diffs and receipts. Model-generated completion text can be wrong;the current Pi diagnostic retained incorrect documents and false reports, and Hermes qualification is unfinished. A structural checker finding is not proof of user-intent correctness. See [the retained evidence](../../bench/MELLUM_20261204.md).

## SenseNova Loop 9B Q8 qualification

**`0.10.0-preview.1` is an experimental early preview, not a qualified beta.** It supports ordinary file/terminal sessions for the exact local model ID `sensenova-loop-9b-q8`. Install the CLI and Hermes bundle from the same preview release using the installation steps above, with this explicit CLI version:

```bash
cargo install incise-cli --version 0.10.0-preview.1 --locked
```

The matching archive is [incise-hermes-v0.10.0-preview.1.tar.gz](https://github.com/pdalinis/incise/releases/download/v0.10.0-preview.1/incise-hermes-v0.10.0-preview.1.tar.gz). Keep project instructions, session history and ordinary coding tools available. `standard` remains the package default; explicitly select `auto` for this workflow.

Use a Hermes build with public `pre_llm_call`, `llm_request`, `tool_execution` and `llm_execution` middleware APIs and NeMo Relay request interception. The recorded host includes NeMo Relay 0.8.4. The read-only setup check below reports missing capabilities; it does not prove runtime dispatch. Use the packaged `examples/sensenova-models.json` provider entry and the [pinned experimental llama.cpp runtime](../pi/README.md#experimental-serving-runtime). Stock-server support is not established. Do not replace another provider or Relay configuration.

The fully exercised candidate recipe enables three independent, default-off options: `INCISE_HERMES_TOOL_ONLY=1` requires actual strict named-tool generation for eligible prepared actions; `INCISE_HERMES_VERIFIED_REPORT=1` constrains eligible completed edit and pending-approval reports; `INCISE_HERMES_VERIFIED_CAP_REPORT=1` constrains eligible native iteration-limit reports. Reports are genuinely generated model output under an eager literal grammar, with no substituted provider answer. Unsupported forms and additional work can remain unconstrained; these options do not guarantee every final answer is factual.

Create a new empty Relay TOML at a separate path, preserving existing configuration, then launch after selecting the example provider:

```bash
HERMES_NEMO_RELAY_PLUGINS_TOML=/path/to/new-empty-relay.toml \
INCISE_PROFILE=auto \
INCISE_HERMES_TOOL_ONLY=1 \
INCISE_HERMES_VERIFIED_REPORT=1 \
INCISE_HERMES_VERIFIED_CAP_REPORT=1 \
INCISE_HERMES_MAX_TOKENS=4096 \
INCISE_HERMES_PARALLEL_TOOL_CALLS=false \
hermes chat --model sensenova-loop-9b-q8 --provider sensenova-local \
  --toolsets incise,file,terminal,skills,todo --max-turns 12 --run-budget 600
```

Use a loopback HTTP `/v1` Chat Completions endpoint, context 131072, temperature 1, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, presence penalty 0 and disabled parallel calls. Separately send `chat_template_kwargs.enable_thinking=false`; leave native reasoning effort unset. The plugin does not install the server, change sampling or restart services. Recognized incompatible strict-runtime requests fail before completion transport.

Prepared and fallback edits retain semantic addressing, input-hash guards, native filesystem policy and explicit approvals. A completed prepared mutation cannot be repeated within its turn. Successful writes attach an actual version-matched structural check bound to the resulting bytes. List readback and observed table values, when provided, are separate from checker findings. A verified report may have `info`, `warning` or `error` status; verification means it matches those bytes, not that the file is clean. The checker never proves requested values or preservation and applies no unsolicited repair.

**Known failure in this preview:** candidate66 passed its broader 25-turn prerequisite run, then made all 37 attempted primary edits correctly but failed factual review on turn37. It deleted `draft: false` and claimed it deleted `draft: true`. The final native edit/check receipts were accurate. The remaining 299 primary turns were not attempted, and no complete56 latency or full336 qualification exists. Review native receipts and actual diffs, especially for free-form summaries after frontmatter deletion. The proposed deletion-report fix is not included in this preview.

The candidate also passed fresh native195 integration turns and an actual focused8 screen; these are scoped prerequisites, not full release qualification or unseen-task accuracy. The [retained cross-host report](../../bench/SENSENOVA_CROSS_HOST_20261201.md) includes source/runtime pins, all failed candidates and the completed failure closeout. One unblinded operator reviewed factual claims.

Historical Incise 0.9 passed 144/144 workflows in a restricted Incise-only composition, including 18/18 table reads, with its recorded narration caveat. That historical qualification does not transfer to ordinary preview sessions. See the [original audit](../../bench/results/sensenova_loop_9b_q8_hermes_qualification_summary_v1_20261130.json).

## SenseNova setup check

The 0.10 archive includes `sensenova_check.py`, a read-only operator diagnostic. It is not registered as a model tool. It checks the selected configuration, profile/environment and matching CLI version/schema without generating a response or changing configuration. Run it with the installed Hermes Python, including for YAML configuration. Replace the paths:

```bash
INCISE_PROFILE=auto \
INCISE_HERMES_MAX_TOKENS=4096 \
INCISE_HERMES_PARALLEL_TOOL_CALLS=false \
/path/to/hermes-python /path/to/incise-plugin/sensenova_check.py \
  --config /path/to/incise-home/config.yaml \
  --binary /path/to/incise --check-host --check-endpoint --json
```

`--check-host` reads middleware capabilities; it does not prove live dispatch. `--check-endpoint` reads only `/models` and refuses redirects. Reports omit credentials and parser input values. `ready` means the inspected recipe and binary checks passed. Live registration, toolset activation, launch overrides and model accuracy require separate checks. Run `hermes plugins doctor --ci incise` in the same home: a zero-exit Doctor with zero registered tools is not a working install.

With `INCISE_HERMES_VERIFIED_CAP_REPORT=1`, the development setup diagnostic also checks the selected readable Relay TOML configuration. Add `--check-host` to check public `llm_execution` middleware and locally construct/roundtrip the installed NeMo request/codec types. This probe initializes no Relay plugins, registers no interceptors or scopes, starts no agent and sends no generation request. It reports cap prerequisites separately from `cap_runtime_dispatch_checked: false`: ready prerequisites do not establish actual capped-request dispatch, generated accuracy or release qualification. Other Relay plugin configurations are flagged as a different recipe. The default-off diagnostic retains its existing checks.

With `INCISE_HERMES_TOOL_ONLY=1`, the diagnostic separately validates the strict option’s Relay file selection and, with `--check-host`, the shared public host/SDK prerequisites. Its `strict_runtime_dispatch_checked: false` field explicitly leaves parser negotiation and native prepared-call dispatch unverified. The diagnostic performs no `/apply-template` probe or completion request.

## Inkling 2 Mini qualification

Inkling 2 Mini now selects guarded routing with `INCISE_PROFILE=auto`. Generic provider aliases can use `INCISE_MODEL_FAMILY=inkling`; `INCISE_PROFILE=standard` remains an explicit opt-out. The adapter preserves the native discovery bridge, supplies host-owned no-argument calls, and includes the existing checkbox inspection. It also resolves a narrow unfiltered three-column read when the heading is unique and every requested column matches the inspected table. That read checks the returned snapshot hash and refuses a stale address. The shortcut declines constraints and ambiguity; requests outside it retain their existing routed or standard behavior.

The tested Hermes build requires at least 64,000 context tokens. The recorded 24 GB M4 Mac mini runs the local UD-Q3_K_XL checkpoint at `--ctx-size 65536 --ubatch-size 128`, with the original Q8 K/V cache and GPU offload unchanged. The initial 64K/default-microbatch startup hit Metal out of memory despite a successful HTTP health response; 32K was restored before the smaller-batch startup passed. Startup logs and exact commands are preserved in the [startup history](../../bench/results/inkling2_mini_q3_64k_20261129_startup_history.json). The plugin does not change the server context or provider decoding settings.

Qualification covers 48/48 distinct tasks: 42 unchanged seed-3 edit successes from the initial 64K run plus six newly measured seed-3 reads after the targeted whole-table repair. An extra whole-read trial at seed 13 also passed. The original fallback had reached the correct table but exhausted the four-turn budget without a final reply; that failed trial remains recorded. This is a qualification with explicitly reused evidence, not a fresh independent 48-task holdout or the ten-seed stability measurement used for the older models. There were zero incorrect changed documents, and the native-surface, argument, source, and saved-output audits passed.

The measured requests used a 2,048-token completion cap, four assistant turns, temperature 0.6, top-p 0.95, top-k 0, min-p 0, repeat penalty 1, native reasoning effort none, and disabled parallel calls. Across all 50 live attempts, including the failed fallback and extra repeat, median CLI task time was 76.7 seconds; the longest took 211.6 seconds. These timings include host startup and model round trips. See the [plan](../../bench/inkling2_mini_q3_hermes_whole_read_v3_20261129_plan.json), [analysis](../../bench/results/inkling2_mini_q3_hermes_whole_read_v3_20261129_analysis.json), and [audit](../../bench/results/inkling2_mini_q3_hermes_whole_read_v3_20261129_audit.json). Pi’s earlier qualification remains scoped to its recorded 32K runtime.

## Troubleshooting

**The plugin is not listed.** Confirm that `~/.hermes/plugins/incise` exists and contains `plugin.yaml`. The installed directory and every configuration reference must use `incise`.

**The plugin is enabled but its tools are missing.** Run `hermes tools enable --platform cli incise`, inspect `hermes tools list --platform cli`, and restart an already-running session.

**`auto` shows the standard tools for Gemma, MiniCPM, Ornith, or Inkling 2 Mini.** Hermes may expose a generic provider alias. Set `INCISE_MODEL_FAMILY=gemma`, `INCISE_MODEL_FAMILY=minicpm`, `INCISE_MODEL_FAMILY=ornith`, or `INCISE_MODEL_FAMILY=inkling` in the environment that launches Hermes. Unknown identities intentionally fall back to standard.

**Doctor selected the wrong binary.** Read the `incise plugin: binary ...` line printed before the report. Resolution is `INCISE_BIN` first; for a source-linked checkout, the newest executable release/debug build comes next; an `incise` found on `PATH` is the final fallback.

**Doctor warns about conditionally absent tools.** The manifest declares the union across profiles. Expected registration is eight for `standard`, twelve for `safe-small`, and twenty-eight for `auto` or `safe-routed`. Direct provider requests receive one route tool or the standard eight; native Inkling requests retain Hermes's three bridge schemas.

**Tools refuse every path.** The plugin fails closed when Hermes file-safety guards cannot load. Run `hermes plugins doctor --ci incise` under the same environment and confirm Hermes is at least 0.21.3.

**After upgrading.** Reinstall the CLI with `cargo install incise-cli --locked --force`, extract the matching `incise-hermes-vX.Y.Z.tar.gz` over the plugin directory, restart Hermes, and run doctor again.

## Development and tests

Build the CLI and run the standalone adapter suite with:

```bash
cargo build -p incise-cli --locked
INCISE_TEST_NO_HERMES=1 INCISE_BIN="$PWD/target/debug/incise" \
  python3 plugins/hermes/test_plugin.py
```

When Hermes is installed locally, omit `INCISE_TEST_NO_HERMES` to exercise the real host file-safety integration. Validate the linked plugin separately:

```bash
hermes plugins doctor --ci incise
```

Doctor prints the selected binary. In a source checkout, rebuild immediately before validation; the plugin chooses whichever executable checkout build is newest. The adapter tests cover binary selection, every profile, registration, model detection and override, provider narrowing, foreign-tool preservation, schema identity, refusal passthrough, path safety, same-file serialization, stale hashes, rollback, compound results, every routed action, and the one-success latch. Markdown edit semantics are tested in the Rust core and the independent Python differential suite.
