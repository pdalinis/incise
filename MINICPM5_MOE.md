# MiniCPM5-15B-A2.5B

## Status

Release-candidate development is in progress. The model is not yet release-qualified. Current evidence is limited to the explicitly named actual-host entry screens; full composition, fresh ordinary workflows, retention, package and platform checks remain required.

The measured backend is ModelBest’s international API, model ID `MiniCPM5-15B-A2.5B`. Provider hardware, precision and checkpoint immutability are not established. Local GGUF and other providers are outside the current measurement.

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

The initial generic-tool comparison and the stopped actual-host screens remain development evidence. Their outcomes are not upgraded after a fix. New candidates receive new committed protocols and result directories.

A qualified candidate requires version-matched Pi and Hermes packages; current-source actual-model results on the full structural composition and fresh ordinary workflows; preservation and completion review; existing-model retention; deterministic suites; and supported-platform CI. No package or website publication follows automatically from passing a local screen.
