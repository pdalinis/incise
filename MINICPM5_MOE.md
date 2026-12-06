# MiniCPM5-15B-A2.5B

## Status

Release-candidate development is in progress. The model is not yet release-qualified. Current evidence is limited to the explicitly named actual-host entry screens; full composition, fresh ordinary workflows, retention, package and platform checks remain required.

The measured backend is ModelBest’s international API, model ID `MiniCPM5-15B-A2.5B`. Provider hardware, precision and checkpoint immutability are not established. Local GGUF and other providers are outside the current measurement.

## Pi configuration

Merge `plugins/pi/examples/minicpm5-moe-models.json` into your existing Pi model configuration. Supply the key through `MODELBEST_API_KEY`; the example contains no credential. Select the `modelbest` provider and exact `MiniCPM5-15B-A2.5B` model, use `INCISE_PROFILE=auto`, and disable thinking.

The configuration uses a 131072-token context, 4096 output tokens, temperature 1.0, top-p 0.95 and disabled parallel calls. The cost fields are unconfigured placeholders, not a claim that the API is free. `/incise-doctor` reports the exact model, routing profile and selected binary.

## Hermes configuration

Merge `plugins/hermes/examples/minicpm5-moe-models.json` into your existing Hermes configuration. The `key_env` field reads `MODELBEST_API_KEY`. Select the `modelbest` provider and `MiniCPM5-15B-A2.5B`, and use `INCISE_PROFILE=auto`. Retain other providers and plugin settings when merging.

The new model preserves Hermes’s native discovery bridge. Resolved tools are invoked through `tool_call` rather than adding a declaration whose handler is unavailable in a lazy-tool session. Hosts without the bridge retain direct routing.

## Completion and fallback

Pi can finish a simple fully resolved edit through the actual guarded executor result. That endpoint is recorded separately from model-written final narration. Requests that require further steps retain model continuation; an executor result must not be presented as a model-written reply.

Standard Incise tools and native reading remain available for requests outside the proven routes. A structural checker report is bound to the file hash and does not prove that all requested content is correct. Do not repair inherited informational or manual findings without user intent.

## Evidence and release gates

The initial generic-tool comparison and the stopped actual-host screens remain development evidence. Their outcomes are not upgraded after a fix. New candidates receive new committed protocols and result directories.

A qualified candidate requires version-matched Pi and Hermes packages; current-source actual-model results on the full structural composition and fresh ordinary workflows; preservation and completion review; existing-model retention; deterministic suites; and supported-platform CI. No package or website publication follows automatically from passing a local screen.
