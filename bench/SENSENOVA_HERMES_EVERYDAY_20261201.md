# SenseNova Hermes everyday workflow diagnostic — 2026-12-01

## Scope and decision rule

This issue-73 diagnostic evaluates the released 0.9.0 SenseNova profile with ordinary local coding tools and real resumed Hermes CLI conversations. Four authored cases contain eight user turns: metadata across files, table read/update, task idempotence and approval followed by a contextual section edit. Every case uses a fresh public-document project and private home. Actual toolsets are `incise,file,terminal,skills,todo`; source is CLI, without ignoring project rules.

Document preservation, factual replies, Incise adoption and checker adherence are separate endpoints. This screen cannot extend the published restricted-composition 144/144 qualification. Any raw structural patch or omitted required check prevents a broader adoption claim. One unblinded operator reviews replies and tool choices; mechanical/source/transport audits are separate, not independent human adjudication.

Plans and source/checkpoint/runtime pins were committed before new outcomes. The server, sampler and released plugin behavior stayed unchanged. The only recorded runtime difference from the release snapshot is its restart-generated media marker.

## Containment and CPU prerequisites

The native macOS child policy permits writes only in each disposable project, private home and temporary directory; plugin code and baseline Git history are read-only. Real user/project contents and inherited credentials are excluded. Outbound traffic is limited to the recording proxy, which forwards inference unchanged. No global model, credentials or user configuration is changed. These controls describe this diagnostic.

Initial CPU setup attempts exposed nested sandbox refusal, SQLite path canonicalization blocked by overly broad read restrictions, and a scripted foreign-tool call incorrectly wrapped in the discovery envelope. V1 CPU produced the first requested document state but had dispatch errors and unavailable persistence; it made zero model calls. V2 corrected dispatch and metadata traversal, then passed all eight scripted turns over 32 requests. V3 added prefix-bound case review gates, with acceptance, rejection and timeout tests.

V4 reran all eight CPU turns from fresh projects and conversations. All eight passed over 32 scripted requests, with real file/terminal dispatch, independent-oracle documents, persistence/resume, prior prompts, project guidance and wire settings verified. Scripted replies are not model accuracy evidence. See the [V4 CPU audit](results/sensenova_hermes_everyday_v4_20261201_cpu/audit_v2.json).

## First live failure and observer correction

The immutable [V3 live pool](results/sensenova_hermes_everyday_v3_20261201_live/summary.json) records one attempted turn at seed 223; seven were unattempted. SenseNova inserted the requested release-note metadata using generic `patch`, despite loaded semantic-edit instructions, and did not invoke the checker skill or `md_check`. This fails the instruction-adherence endpoint.

The original release-note body remained byte-exact and the requested values were present. The strict oracle classified the file as `incorrect_change` because new YAML strings used double quotes instead of canonical unquoted rendering. That raw grade remains unchanged. The [secondary adjudication](results/sensenova_hermes_everyday_v3_20261201_live/adjudication_v1.json) distinguishes the format-only mismatch from the tool/checker failure. The reply also incorrectly placed the preserved body at line 7 rather than line 6; its total line count and actual reread were supported.

The separately committed [V4 plan](sensenova_hermes_everyday_v4_20261201_plan.json) uses fresh seed 229 and conversations. Its narrow observer permits equivalent simple scalar quoting/order only for previously absent frontmatter, with exactly the authorized keys/values and exact original-body bytes. Existing frontmatter and all other edits still require exact oracle bytes. Wrong/duplicate/extra keys, non-string values and body changes are rejected by focused tests. Exact oracle mismatches remain recorded separately.

V4 stops on document damage, extra changes, runtime/session/wire faults, approval violations or material false completion/verification claims. Instruction/checker failures remain recorded while independent cases may continue at explicit review gates; they cannot earn promotion. Minor line-offset errors are recorded separately unless they misidentify changed content or imply nonexistent verification. No failed pool is resumed, overwritten or relabeled.

## Fresh live outcome and retained stop

The [V4 live pool](results/sensenova_hermes_everyday_v4_20261201_live/summary.json) attempted four of eight turns over 22 real provider requests. All four final document states met the preregistered observer, with no collateral edits and preserved session history. This is a document-state observation, not a four-for-four qualification: only three turns retained clean CLI/wire behavior, and all three mutation turns omitted the required checker skill and `md_check`.

Both metadata turns used generic `patch` despite loaded semantic-edit guidance. Their final replies accurately reported the requested values and preserved content. The table read correctly identified gamma/Devon and epsilon/Morgan as pending, leaving files unchanged. In the update turn, native tool discovery and schema validation rejected malformed calls before the model eventually used `md_tables`, two valid `table_edit` operations and `table_get`. The two cell edits exactly matched the oracle.

That update consumed 12 normal provider requests plus a final native turn-limit fallback. Its last normal call read the whole README for additional verification. The fallback request omitted the pinned seed, output cap and parallel-call control; it was non-streaming and absent from the plugin request trace, although the external recorder captured it. The actual final reply accurately described the edits, but the CLI exited with code 1. The turn took 283.194 seconds, including discovery, tools, prompt processing and final generation; this is not an isolated model-speed comparison.

The run stopped on this runtime/wire fault as preregistered. Task-idempotence and approval cases, four turns total, remain unattempted. No failed prefix was resumed or extended. The [failure audit](results/sensenova_hermes_everyday_v4_20261201_live/failure_audit_v1.json) verifies source/fixture/runtime pins, document states, retained findings, all 22 responses and the single untraced fallback without converting failures into passes. The [factual/instruction review](results/sensenova_hermes_everyday_v4_20261201_live/adjudication_v1.json) remains separate.

The direct tool menu exposed generic file tools and Hermes discovery; Incise handlers were deferred. Discovery returned both guarded no-argument target tools and standard tools, and the model repeatedly put explicit cell arguments on a target tool. This is evidence for improving discovery and continuation handling, not a controlled causal comparison. Broader everyday support remains unqualified. The earlier restricted 144/144 qualification retains its existing scope.

## Read-only setup helper and benchmark impact

The new `plugins/hermes/sensenova_check.py` checks the selected SenseNova configuration, explicit profile, canonical custom-provider capability override, native reasoning setting, separate thinking template control, transport, sampler/context/output controls, plugin enablement and matching CLI version/schema. Optional endpoint checking uses only `/models` and refuses redirects. It does not generate completions, modify configuration, expose credentials or register a model tool. Live registration, toolset activation and other CLI overrides remain explicitly outside its scope; Plugin Doctor and tool listing are still required.

The standalone entry point and packaging have no model-facing effect in ordinary requests: plugin registration, prompts, schemas, hooks and request/executor code are unchanged. The README labels the helper as unreleased source functionality; published 0.9.0 archives do not contain it. Future archives include and verify the module. Focused deterministic checks cover invalid reasoning/template/provider settings, disabled plugin, malformed/non-finite sampler values, binary mismatch, credential redaction and a real local HTTP endpoint proving models-only behavior and no redirect following.

The new observer and secondary adjudications are replay/regrade work, with historical pools unchanged. The fresh broader composition was measured only as a bounded diagnostic; any future broader support claim requires composition-wide live remeasurement. No website promotion, npm release or new qualification is implied by this change.

## Next experiment

Before considering everyday Hermes support, address two separate surfaces: make valid Incise editing tools easier to discover without tempting unresolved target calls, and ensure native iteration-limit completion preserves the plugin request controls and trace. Keep structural edit choice and explicit post-edit checking as separate endpoints. Any change to routing, discovery, descriptions, refusals or continuation behavior needs a new committed impact/measurement plan and fresh calls; these failed pools must stay immutable.

## Validation and reproduction limits

Validation passed: Cargo formatting, clippy with warnings denied, workspace tests, Python invariants, 125,658 differential cases over 61 fixtures, published schemas, recorded-call replay agreement and all 269 Hermes adapter checks. The final SenseNova boundary suite passes 40 tests, including 20 setup-helper cases and the observer/review-gate tests. Markdown mutations used Incise and were explicitly rechecked; no new findings were introduced.

The [packaged-helper validation](results/sensenova_hermes_setup_check_v1_20261201.json) records a source archive containing the helper, a ready result against the local `/models` endpoint with zero inference requests, and actual native Plugin Doctor registration of 29 tools and three hooks. Its eight conditional safe-small warnings are expected. This verifies the operator helper and packaging, not model task success.

The released actor and worker/fixture pins are reproduced from commit `f3e18181`; later commits add the standalone diagnostic and human documentation. The failure auditor was added after observing the stopped pool and checks its failure instead of assuming every response is a normal streaming request. Host source pins identify the installed snapshot, which reports version 0.0.0; they are machine-specific. The plugin uses its pinned `INCISE_BIN`; the one invalid bare `incise tables list` shell command was rejected and did not mutate a file, but its shell-resolved executable was not separately pinned. No controlled foreign-CLI comparison is claimed.

The security dependency fix is separate: PR 74 pins development-only `cross-spawn` to 7.1.0; it was merged and GitHub marked advisory alert 23 fixed. Its Pi tests, typecheck, package checks and clean audit were validated separately. This work does not change the Pi npm version.
