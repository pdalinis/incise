# Incise for Hermes

This plugin gives Hermes Agent a model-agnostic eight-tool Markdown interface plus guarded request routing for measured Gemma, MiniCPM, Ornith, and Inkling 2 Mini models, and the canonical SenseNova Loop 9B Q8 workflow under `auto` in 0.10. Models can inspect and edit tables, lists, sections, and YAML frontmatter without reconstructing the surrounding document.

The adapter keeps Markdown semantics in the `incise` binary. Hermes owns tool registration, model-request narrowing, filesystem policy, same-file serialization, rollback, and the one-successful-mutation turn guard.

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

## SenseNova Loop 9B Q8 qualification

Incise 0.10 adds an ordinary file/terminal workflow for the exact `sensenova-loop-9b-q8` identity under `auto` or explicit `safe-routed`. Install the CLI and Hermes archive from the same release. This workflow requires Hermes support for both `llm_request` and `tool_execution` middleware; check the actual installed build with the setup diagnostic below. The tested installed snapshot reports version 0.0.0 and is identified by source hashes, not that version string alone.

Merge the [configuration example](https://github.com/pdalinis/incise/blob/main/plugins/hermes/examples/sensenova-models.json) into a chosen Hermes home, preserving your other providers and plugins. The example is included in this package at `examples/sensenova-models.json`. It targets `http://127.0.0.1:8081/v1`. The tested host normalizes the provider alias to `custom`: set `agent.reasoning_effort` to null and `model_overrides.custom.sensenova-loop-9b-q8.supports_reasoning` to false. Separately send `chat_template_kwargs.enable_thinking=false`. Native reasoning-effort values are incompatible with this server.

Use `tools.tool_search.enabled: off` for the recorded direct-tool composition; `mode: off` is not the native configuration key. The sampler is temperature 1, top-p 0.95, top-k 0, min-p 0, repeat penalty 1 and presence penalty 0, with 131072 context tokens, 4096 output tokens and parallel calls disabled. Provider `extra_body` retains the output/parallel controls on Hermes's native iteration-summary path. For seeded reproduction, set the same seed there and in `INCISE_HERMES_SEED`; ordinary unseeded use does not need a fixed seed.

After enabling the matching plugin in your chosen home, start a fresh conversation. This controlled one-shot form reads the request from stdin and retains project rules and normal file/terminal tools:

```bash
HERMES_HOME=/path/to/incise-home \
INCISE_BIN=/path/to/incise \
INCISE_PROFILE=auto \
INCISE_HERMES_MAX_TOKENS=4096 \
INCISE_HERMES_PARALLEL_TOOL_CALLS=false \
hermes chat --query-file - --oneshot --format stream-json \
  --model sensenova-loop-9b-q8 --provider sensenova-local \
  --toolsets incise,file,terminal,skills,todo \
  --max-turns 12 --run-budget 600 --in /path/to/project
```

Prepared operations keep their existing host-resolved addresses and hash guards. Fallback edits perform actual CLI structural inspection and use `--if-match`; successful writes attach a checker report bound to the resulting hash. Read those receipts without inventing model-issued reader/checker calls. Checks do not prove requested values are correct. Narrow explicit typed-value and quoted-item guards reject conflicting tool arguments before mutation, without normalizing user data. Other syntax follows normal routing and refusals. Do not repair unrelated findings without user intent.

Generic structural patches are directed to Incise while coding/prose tools remain available. Approval/no-edit/prerequisite policies and completed prepared bindings also constrain hidden standard mutations. Real model-written replies and disk-resumed user turns remain part of the workflow. Hermes's iteration-limit summary bypasses plugin request framing and restores its original tool menu; the dedicated negative gate records that native behavior. Reaching the limit is not a completed positive editing workflow.

The [cross-host report](../../bench/SENSENOVA_CROSS_HOST_20261201.md) records the exact candidate sources, runtime, project instructions and qualification status. Other aliases, quantizations, sampling/context settings and arbitrary tool catalogs do not inherit its results. The plugin does not download weights, restart the server or silently alter provider sampling.

Historical result: Incise 0.9's restricted Incise-only `safe-routed` composition passed 144/144 frozen-task workflows, including 18/18 table reads. Its genuine model-written replies differ from the earlier Pi executor endpoint. Those counts do not qualify the 0.10 ordinary-tool composition. The [original audit](../../bench/results/sensenova_loop_9b_q8_hermes_qualification_summary_v1_20261130.json) and [retained report](../../bench/SENSENOVA_LOOP_9B_Q8_HERMES_20261130.md) preserve source pins, failed candidates and the seed-181 subtree-level narration caveat. Review was one unblinded operator, not independent human adjudication.

Fallback edit receipts distinguish before-edit inspection from the resulting state. After list additions or checkbox updates, the plugin also reads the addressed list with Incise and exposes the actual items only when the reader hash, path and list address match the completed edit. This readback is separate from the structural check; deleting an item does not trigger an ordinal-based readback because list identities can shift. Explicitly adding frontmatter keys can create a missing YAML block while preserving the existing document body.

With ordinary native file and terminal tools, a completed simple prepared write retains its declaration for the final reply to allow prompt-prefix reuse. The binding remains closed for execution within that turn: repeat calls are refused before the CLI runs. Missing or failed verification still requires a real check; retaining a declaration never marks verification successful.

A verified check receipt binds the report to the edited bytes; it does not mean the report is clean. Clean requires clean status and zero findings. Informational, warning and error findings retain their actual status and repair classes; no unsolicited repair is applied.

The continued-development retention screens through candidate59 use the [pinned experimental llama.cpp runtime](../pi/README.md#experimental-serving-runtime), including its named-tool filtering correction. Those Hermes screens use the normal parser branch without `incise_tool_only`; `INCISE_SENSENOVA_TOOL_ONLY=1` remains the separate Pi option. The latest eight-turn result does not establish behavior on an unpatched stock server. Runtime compilation and server configuration are separate operator steps; the plugin neither installs the server nor changes its service configuration. Full ordinary-session release qualification remains open in the [cross-host report](../../bench/SENSENOVA_CROSS_HOST_20261201.md).

Experimental development option: launch Hermes with `INCISE_HERMES_VERIFIED_REPORT=1` to constrain eligible final table-edit reports. This option is off by default and requires a loopback HTTP llama.cpp `/v1` Chat Completions endpoint with eager GBNF grammar support, `parallel_tool_calls: false`, `extra_body.chat_template_kwargs.enable_thinking: false`, and a sufficient explicit token budget. It does not apply to other providers or API modes. Protocol feasibility is measured on pinned llama.cpp source `c5d9ad576`; candidate57 ordinary-workflow efficacy and release qualification remain unverified.

The constraint applies only after a complete, conservatively recognized table-update request has succeeded, actual Incise rows observes all requested values, and the current file hash matches its verified structural check. The public request hook supplies `tool_choice: none` and a literal grammar for a JSON report containing the file, table, row, observed values and separate checker status/count/finding kinds. The model emits the constrained response; the host neither substitutes a provider answer nor filters generated text. This measures an engineered constrained endpoint, not unconstrained factual reasoning. Existing output formats, required/named tool choices, stop sequences, insufficient budgets, incomplete/stale/denied observations and requests with additional work decline the constraint. Other requests retain their existing behavior. This experimental option does not replace the original cross-host accuracy or full-session latency release gates.

The continued-development candidate58 keeps the completed prepared tool declaration in an eligible constrained final request so the template can retain its earlier tool preamble. It does so only after the same eager literal grammar and `tool_choice: none` are established. This declaration does not authorize another edit: the existing native completed-write guards still refuse repetition. If the report constraint declines, the completed declaration is removed as before. Read-only template comparison shows a longer matching prompt prefix; a model speedup and ordinary-session release qualification remain unverified for this candidate.

Candidate59 adds a separate, default-off development option for native iteration-cap reports: set `INCISE_HERMES_VERIFIED_CAP_REPORT=1` and select an explicit empty local TOML file with `HERMES_NEMO_RELAY_PLUGINS_TOML=/path/to/new-empty-relay.toml`. Create that file at a new path; preserve any existing Relay configuration. The tested installed Hermes includes NeMo Relay 0.8.4. No exporter is configured by the empty file, and the plugin does not edit the installed host or server. The table-report option above is independent.

The cap option uses public `llm_execution` and NeMo request interception. An opaque transport header binds normal requests to their owned Incise turn; the cap is recognized from the matching native parent/runtime and `iteration_summary` metadata, never from user text alone. Session end, turn replacement and plugin unload invalidate bindings. This additional integration is experimental: scoped public-API/native ownership probes passed, but production model qualification remains open.

Only a conservatively recognized read-only request with an unambiguous pair of answer-source files is eligible. Actual returned preliminary file reads and literal `pwd` commands are reported separately, with per-call partial-read coverage. Both answer-source files must lack any read result, and other executed tools or commands decline the constraint. The bounded JSON report states incomplete work and answers not established by this turn's source reads; it supplies no guessed versions, completed-read aggregate, merged snapshot, current hash or structural-check claim. The actual model generates the report under an eager literal grammar. Caller formats/grammars, required tool choices, stale ownership, conflicting provider settings and insufficient budgets decline the constraint.

Candidate58's broader actual negative screen failed when the unconstrained cap called one partial file read plus one command “2 of 4 requested read steps completed.” The original task requested three document reads and a command; that failed result remains recorded. Candidate59 is intended to address that factual failure and has not yet passed the original cross-host release gates.

Candidate60 adds experimental `INCISE_HERMES_TOOL_ONLY=1` support for current, fully resolved and authorized prepared writes with closed empty arguments. It requires the same explicit empty Relay TOML and supported public host/SDK APIs as the cap option, plus the qualified strict parser. The option is off by default and independent of both reporting options. The intended qualification recipe enables all three.

The request interceptor requires actual named-tool generation using `incise_tool_only=true`, preserving the ordinary tools, prompt and other request parameters. Before sending the completion it checks local `/props` and `/apply-template` without inference, requiring equal strict/normal prompts and rejection of invalid strict choices. Recognized owned requests with unsupported runtime or competing caller constraints raise inside the provider chain before completion transport. Other sessions and unresolved, approval, read-only or completed work are not forced. After an actual prepared attempt returns or raises, ordinary final reporting resumes; tool errors still require truthful model narration. The integration supplies no provider response and performs no direct edit.

This change follows candidate59’s actual broader failure: the model claimed a section promotion succeeded without emitting a tool call, and the file was unchanged. That failed result remains recorded. Candidate60 control tests and public SDK probes do not establish actual model accuracy, complete native dispatch, runtime capability on a given service or release qualification. The original cross-host gates remain required.

Candidate61 extends the existing default-off `INCISE_HERMES_VERIFIED_REPORT=1` option to one fully matched prepared heading-level promotion request. The current user message must contain only the explicit Markdown file context and complete promotion instruction; extra work, clauses or paragraphs decline this report constraint. A genuine native success must supply the exact executed arguments and a matching current-hash checker report before the model generates the bounded JSON final.

The promotion report contains `status`, `file`, `operation`, `resolved_input` and separate `structural_check` status/count/finding kinds. `resolved_input` describes the address used for the edit: promoting a heading can move it outside its former parent. The report supplies no descendant names or inferred current outline. Native completed-write guards remain enforced. Existing caller constraints and unsupported transport/settings decline this option. Its eligibility is narrower than all prepared writes; other work retains the existing loop and reporting behavior.

This follows candidate60’s failed actual test: the tool and checker succeeded, but the model invented descendant names. That output remains failed and preserved. Candidate61 is unqualified development code; deterministic tests do not establish generated accuracy, native install/runtime behavior or the original cross-host release gates.

Candidate62 extends the existing default-off `INCISE_HERMES_VERIFIED_REPORT=1` option with current-turn checker context after actual generic semantic fallback writes. It validates the guarded Incise inspection, native mutation and checker receipt, then revalidates current file hashes before adding literal status, finding count and grouped finding kinds to the next request. Each file retains only its latest successful checked write. Stale, unsafe, foreign, policy-blocked, prepared, read-only and no-op results do not supply this context. Storage is bounded to eight files and 16 KiB; overflow declines the optional context for the rest of that turn.

The fallback context preserves tools and caller request controls, adds no generation grammar, and explicitly requires finishing remaining work. Its checker facts do not prove requested values or whole-request completion. This is an unproven reporting-guidance hypothesis, not an enforced final answer or release qualification. Candidate61's resumed metadata edit and actual clean/zero-findings checks succeeded, but its final reply omitted the required check report; that failed broader result remains retained. Fresh candidate62 model qualification and all original cross-host gates remain required.

Candidate63 also uses `INCISE_HERMES_VERIFIED_REPORT=1` to add a short current-menu reminder during ordinary same-family fallback. It names only the currently advertised semantic editor and explains that a previous turn’s prepared function may no longer be available. It supplies no edit values, preserves caller controls and all tools, and leaves the actual checker context separate. This is an unqualified prompt hypothesis: candidate62 exhausted the resumed metadata turn on searches and reads without editing, so its actual reporting-context efficacy remains unverified. Native context provenance tests do not establish model accuracy.

Candidate64 extends the same default-off option to fully matched prepared section renames, body replacements, appends, subtree deletions and insertions, including the complete requested child tree. Each supported request must consume the entire current user instruction and agree with the native resolved arguments; unknown forms and additional work decline the constraint. The model-generated report keeps executed inputs separate from structural checker status, count and finding kinds. It infers no final outline, descendant names or content correctness from a clean check. This addresses candidate63’s retained primary failure: all24 documents were edited correctly, but turn24 claimed the structural check confirmed edit correctness. Candidate64 remains unqualified until fresh native and live testing passes the unchanged cross-host gates.

Candidate65 extends this default-off reporting option to complete prepared table-row additions with named or ordered values. The entire request must match and agree with the actual native table address and values; extra work, unsupported forms and conflicting caller controls decline the constraint. The report labels those values as executed inputs and keeps the file-level structural checker status, count and grouped finding kinds separate. It does not infer finding locations or claim that the checker verified row contents. This addresses candidate64’s retained primary failure: the table edit was correct, but the reply incorrectly placed findings from two different tables in the edited table. Deterministic tests do not establish model accuracy; fresh packaged native and live qualification, including all original cross-host gates, remains required.

Candidate66 also uses this default-off reporting option for single-line approval-only requests beginning with an explicit ask for approval or confirmation before an edit, or a stated desired edit followed by an explicit approval instruction. The model generates a bounded JSON report with `status: awaiting_approval`, the verbatim `user_request`, `mutation_status: not_performed` and the question `May I proceed with the requested edit?`. The request is metadata, not a claim of file inspection, resolved addressing or completed execution. Both native mutation guards continue to block edits while approval is pending. This prevents a free-form approval proposal from silently changing quoted task text, as candidate65 did.

The constraint requires the current owned turn, its exact user request in outgoing history, the exact SenseNova identity, ordinary coding tools, the same compatible local eager-GBNF endpoint and sufficient explicit token budgets. Additional steps, unsupported sentence patterns, compound instructions, response-format directions, conflicting caller controls and oversized reports decline this optional constraint; other approval behavior remains unchanged. A later turn creates a new policy and cannot inherit the report as approval. Unit tests are deterministic evidence only: candidate66 packaged integration and fresh model qualification, including all original cross-host accuracy and latency gates, remain unverified.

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
