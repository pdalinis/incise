# Base LFM3 routing prototype v1 report

## Change and motivation

Added the explicit experimental Pi profile lfm3-routed for base LFM3. It reuses existing hash-guarded host-owned operations for literal list insertion and complete section trees. The model-facing standard schemas and CLI core are unchanged. LFM3 remains on standard under auto; this local prototype is not a new production recommendation.

The completed base-LFM3 traces showed marker text being duplicated in a list payload and a child section becoming a sibling after an invalid position. The existing routing implementation can resolve both requests in the host. However, many of its intent recognizers expect the action to end the request. The LFM3 harness appends its preservation instruction, preventing those routes from matching.

The opt-in profile recognizes the exact single-line file/task/preservation envelope for routing, while preserving the original event and model user prompt. It retains the file path in a quoted routing prefix. Unknown envelopes, multiline tasks, extra suffix constraints, and conditional or negative framed instructions decline routing. Unframed requests retain the existing routing grammar. This does not strip markers or weaken CLI refusal checks.

## Deterministic evidence

The final named artifact bench/results/lfm3_route_preflight_v1_final_20261115.json compares direct route resolution and executor application on copies of all 48 frozen fixtures. The earlier bench/results/lfm3_route_preflight_v1_20261115.json preserves the initial guard snapshot; the final snapshot additionally declines leading-whitespace envelopes and if/when/provided constraints, with identical route counts. No model inference was performed.

- Existing safe-routed with the LFM3 harness framing: 11/48 requests route; all 11 directly executed editing operations are correct.
- Existing safe-routed with supported canonical framing of the same instructions: 47/48 requests route; all 42 editing operations are correct. Five other routes are table reads.
- Experimental lfm3-routed with the original harness framing: 41/48 requests route; all 41 directly executed editing operations are correct. The seven remaining requests fall back to the standard surface.

All eight diagnostic edits resolve and execute correctly through the new opt-in route path, including mixed-marker list insertion and the Troubleshooting/Logs/Common errors tree. These are executor outcomes, not model accuracy results. The direct audit supplies the empty model arguments to already compiled host-owned tools; it cannot establish whether LFM3 will select those tools or stop after success.

The artifact pins fixture and implementation hashes and the CLI binary. Reproduce it with python3 bench/lfm3_route_preflight.py --out NEW_PATH.json. The probe runs only on temporary copies and refuses to overwrite its output.

## Tests and limits

Unit coverage includes literal item text, complete insertion trees, paths with spaces, CRLF framing, unsupported constraints and fallback, plus explicit-profile selection while auto retains standard for LFM3. The real-CLI integration test loads the profile, verifies that the original user event is unchanged, inserts the mixed-marker item with exact outside-byte preservation, rejects a second mutation and returns to standard tools for an unsupported envelope.

Benchmark impact: composition-wide live remeasurement required for adopting this profile. Existing measured claims remain scoped to the unchanged standard, safe-routed and auto configurations and their historical pools. Deterministic route coverage does not refresh any LFM3 accuracy claim. In particular, the broad safe-small diagnostic previously regressed, so this profile must be measured directly rather than assumed to work from its smaller active tool surface.

Next measurement: compare base LFM3 standard versus lfm3-routed with matched fresh tasks/seeds and original decoding, preserving raw requests, responses, dynamic tool surfaces, route provenance and final documents. Include route failures, unsupported requests and unintended changes, not just successful compiled operations. Pass a full-composition live gate and fresh-document checks before considering auto selection. No adapter comparison or custom training is part of this work.
