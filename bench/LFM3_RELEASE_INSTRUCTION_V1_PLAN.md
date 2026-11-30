# Base LFM3 release instruction v1 plan

## Hypothesis

Benchmark impact: targeted live remeasurement of one model-facing route instruction. Saved gated release-bump failures at seeds 708/709 repeatedly read an unchanged file while planning native edits and never call frontmatter_release_target. The host message says both existing string keys were inspected, but the route actually verifies that version exists and released is absent. This factual mismatch is a candidate cause, not an established causal explanation.

Test changing only the sentence "Incise inspected both existing string keys and activated frontmatter_release_target." to "Incise verified the existing version string and the absent released key, and activated frontmatter_release_target." Keep the tool name, description, argument schema, resolved updates, every other system instruction, original user text and native-write gate identical. Implement the substitution in a benchmark-only wrapper. Do not change the production profile or historical results.

## Design and gates

Run four fresh sessions: the existing release-bump task, seeds 810 and 811, original-instruction and corrected-instruction conditions, paired adjacently with first condition alternated by seed. Both conditions use lfm3-routed and hide native edit/write after a validated route; retain read. Use original decoding, base official Q8 LFM3, pinned llama.cpp b11960, no adapters, 32768 context, eight-turn cap, 8192 tokens per request and 1800-second session wall timeout. Leave the separate MiniCPM server alone.

Before inference, commit this plan and collector. Deterministically exercise the correct route through actual Pi sessions in both conditions and require correct resulting documents, exact shared host arguments and matching first provider requests after substituting precisely the one sentence. Refuse missing or duplicate substitution anchors. Retain the standard unsupported-request fallback and prove idempotent native fallback writes on copies. Freeze all sources, tool definitions, task/fixture, actual first requests, runtime/binary and parser-probe provenance in a new manifest.

Every actual first request must match its frozen capsule with the assigned seed. Keep concurrent raw response capture, exact request/wire/rendered-prompt records and per-turn documents. Stop on configuration, capture, confinement, worker or source-hash failure; preserve evidence. Do not retry transports or stop for efficacy. Count session wall timeouts as outcomes. No observation or instruction changes in response to live scores.

## Endpoints and interpretation

Primary endpoints are final strict and supplemental intent-audited correctness and whether the resolved route is attempted and succeeds. Also retain read/native-write attempts, harm, requests, generated tokens, latency and four/eight-turn checkpoints. Two fresh seeds on one previously failing task are diagnostic only. A promising result supports a candidate wording repair, not a general model-quality claim or automatic adoption.

The broader gated-versus-ungated evaluation is a separate experiment. Its two arms will use the same original release instruction so that only native-write exposure varies. This targeted probe is not pooled with that experiment, and no adaptive instruction choice will be made while the broader run is collecting.

## Artifacts

Use new prefix bench/results/lfm3_release_instruction_v1_20261116. Preserve deterministic preflight and fallback traces, immutable manifest, append-only live sessions, checkpoints, exact raw capture and final analysis/parser replay/report. Progress JSON is explicitly mutable. Final reporting uses only saved records, validates sources, capsules and population again, writes Markdown through Incise and commits only explicitly named owned artifacts when the index is clear. Historical pools remain scoped to their original settings.
