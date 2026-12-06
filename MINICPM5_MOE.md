# MiniCPM5-15B-A2.5B

## Status

Incise `0.10.0` promotes the qualified MiniCPM5 MoE release candidate to a stable release. The initial stable promotion changed version metadata, documentation and release packaging while preserving runtime code. Subsequent integration of main adds explicit opt-in Pi `plan` and `consensus` profiles; MiniCPM5’s qualified `auto` route and Rust editing algorithms remain unchanged. See the [post-integration request/execution comparison](bench/results/minicpm5_moe_stable_merge002_20261206/summary.json). Actual-host CPU request/execution equivalence is recorded in the [stable promotion receipt](bench/results/minicpm5_moe_stable_promotion001_20261206/summary.json). The [RC qualification decision](bench/results/minicpm5_moe_rc_final029_20261206/qualification.json) and all historical pools remain unchanged.

The measured backend is ModelBest’s international API, exact model ID `MiniCPM5-15B-A2.5B`. The measured hosts are Pi SDK 1.7.0 and the installed Hermes CLI `0.23.6+1.g7decb5e` (commit `7decb5e6474e612d427ca11fcaa04941e4d4e8b1`, branch `local/gemma-tooling-v5`). These results retain that exact host scope. Provider hardware, precision, checkpoint immutability and deterministic seeding are not established.

Install matching [0.10.0 packages](https://github.com/pdalinis/incise/releases/tag/v0.10.0). Pi uses `pi install npm:pi-incise@0.10.0`. The CLI is `cargo install incise-cli --version 0.10.0 --locked`, or an extracted native archive with `INCISE_BIN` set to its absolute executable path. Hermes uses `incise-hermes-v0.10.0.tar.gz` with the matching CLI. No model installation is required for this hosted recipe.

## Pi configuration

Merge `plugins/pi/examples/minicpm5-moe-models.json` into your existing Pi model configuration. Supply the key through `MODELBEST_API_KEY`; the example contains no credential. Select the `modelbest` provider and exact `MiniCPM5-15B-A2.5B` model, use `INCISE_PROFILE=auto`, and disable thinking.

The configuration uses a 131072-token context, 4096 output tokens, temperature 1.0, top-p 0.95 and disabled parallel calls. The cost fields are unconfigured placeholders, not a claim that the API is free. `/incise-doctor` reports the exact model, routing profile and selected binary.

## Hermes configuration

Merge `plugins/hermes/examples/minicpm5-moe-models.json` into your existing Hermes configuration. The `key_env` field reads `MODELBEST_API_KEY`. Select `modelbest`, exact model ID `MiniCPM5-15B-A2.5B` and `INCISE_PROFILE=auto`. Retain other provider and plugin settings when merging.

The release recipe sets `tools.tool_search.enabled` to `off`, publishing full tool schemas eagerly. This setting is included in the example. Lazy-discovery pools are development evidence and do not qualify this eager recipe. Fully resolved lazy bridge invocations retain transport compatibility, but that is separate from release qualification.

## Completion and fallback

Pi can finish a fully resolved edit or query through its actual guarded executor result. Those native SDK receipts are recorded separately from model-written narration. Multi-step requests retain continuation unless every operation and value is owned by a complete binding. Supported complete compounds include typed metadata, release sections with children, and an ordered section append followed by a checkbox change. Approval recovery requires the immediately paired native approval receipt from the same session branch; assistant prose supplies no edit arguments.

For recognized structural requests, the MiniCPM Pi profile offers Incise and readers while withholding native edit/write/bash. It restores coding tools for mixed code requests and subsequent turns. Paragraph edits remain available. Relative code-file paths resolve from the current project directory. Fallback actions preserve literal table pipes and explicit scalar types without changing the Rust core or other models’ published schemas.

Hermes uses eager schemas, blocks native structural patch bypasses for this exact model, and attaches version-matched inspection and checker receipts to semantic edits. Fully owned query and write completions use actual receipts at the current file hash; queries with zero matches remain empty. A checker report describes its matching file hash; it does not prove that all requested work is correct. Report literal statuses and leave unrelated manual or explicit findings alone.

## Evidence and release gates

The initial comparison, stopped screens and all superseded candidates remain development evidence. Their outcomes are not upgraded after a fix. Each candidate uses its own committed protocol and result directory. Earlier MiniCPM5 2B Q8, Gemma, Ornith, Inkling, SenseNova and Mellum claims retain their original models, versions and scope.

This candidate requires version-matched packages; complete current-host-source structural, fresh and retained-session cohorts; preservation and factual review; prior-model retention; archive/configuration checks; deterministic suites; and supported-platform CI. Current Hermes results are retained only where every measured Hermes runtime file and the binary match the final source; later changes were confined to Pi. The final decision and CI provenance are recorded separately from the mechanical audit.

Prior-model retention compares actual first-request bytes against main across four structural families: 20 Pi and 24 Hermes comparisons. These CPU checks do not refresh earlier model quality results. Extracted packages also pass actual-host CPU workflows and real provider-configuration loading with dummy-key authentication. The API key is absent from examples, packages and logs.

## Measured RC workflows

The current-source cohorts passed exact final and permitted intermediate document checks, required answers, code postimages, actual command output and factual completion review.

| Host   | Cohort          | Passed | Mean wall seconds | Output tokens per workflow |
| ------ | --------------- | ------ | ----------------- | -------------------------- |
| Pi     | Full structural | 96/96  | 1.83              | 19.2                       |
| Pi     | Fresh ordinary  | 50/50  | 3.25              | 108.6                      |
| Hermes | Full structural | 96/96  | 7.36              | 48.6                       |
| Hermes | Fresh ordinary  | 50/50  | 8.37              | 118.7                      |

Both hosts also passed two five-turn retained sessions: 10/10 user turns per host. They cover approval, actual receipt recovery, a read-only answer, typed metadata and a paragraph edit that preserves earlier work. All four selected mixed-code trials changed metadata and code and ran the real command with output `4`.

Pi used actual native executor completion in 94/96 structural and 26/50 fresh trials. Those receipts are separate from model-written narration. Hermes reports from actual guarded execution and current-hash receipts. Host routing does substantial work; these are integration results. Wall times include host/observer overhead under concurrent validation and are not a controlled production comparison or raw generation tokens/s.

Each structural cohort contains 48 tasks at two seeds; each fresh cohort contains 25 authored tasks at two seeds. The fresh cases were used during development and are not independent holdouts. Ordinary tasks allow eight provider turns; the mixed code/Markdown/command task allows twelve, with the same 180-second timeout and 4096 output-token limit. There are no outcome retries within a named pool. Earlier failures remain in the development index.

Four unchanged escaped-cell query trials preserve a preexisting manual `table.non_rectangular` error in the frozen fixture. Other informational alignment findings also remain unchanged. The matching checker receipts retain their literal statuses; these files are not called clean.

See the [prospective cohort selection](bench/minicpm5_moe_rc_final_selection029_20261206_plan.json), [mechanical audit](bench/results/minicpm5_moe_rc_final029_20261206/mechanical_audit.json), [factual review](bench/results/minicpm5_moe_rc_final029_20261206/narration_review.json), and [retained development inventory](bench/results/minicpm5_moe_rc_development_index_v2_20261206.json).
