# LFM3 paired evaluation plan

## Question and scope

Recorded 2026-11-13 before outcome-bearing LFM3 trials. Does adding released Incise 0.5.0 tools improve LiquidAI/LFM3-1.7B file editing compared with the same agent using ordinary file tools? Prediction: higher correctness and fewer harmful edits. Benchmark-impact classification: composition-wide live remeasurement required for this new model; no product behavior changes. Do not tune profiles or add LFM3 to automatic routing in this campaign.

## Population and pairing

Use the frozen 48 tasks loaded by pi_composition.load_tasks: 6 table edits, 10 list edits, 15 section edits, 11 frontmatter edits, and 6 table reads. The primary endpoint covers the 42 editing tasks. Report the six reads separately as exploratory evidence. Run smoke at seed 100 (96 trials), then ten trials per task per arm at seeds 0 through 9 (960 trials). Exclude smoke from inference. Run task-major, seed-major pairs and alternate which arm goes first by seed parity. Freeze task, fixture, worker, schemas, prompts, runtime, binary, and source hashes in the manifest before smoke.

## Fixed environment

Official LiquidAI/LFM3-1.7B-GGUF Q8_0 weights at revision cd0c74c575b5c416f3011b5b4c298077f26ca8c2; llama.cpp b11960 (0.8.0); a dedicated loopback port 8082. Keep the existing port-8081 server running. Record actual runtime version, launch arguments, model SHA-256, and source metadata. Use context 32768, one slot, Metal GPU offload, f16 KV cache, flash attention, cache RAM 0, and cache_prompt=false. Pi SDK 1.0.4, production Incise Pi extension 0.5.0, and version-matched installed binary. Enable reasoning with enable_thinking=true and preserve_thinking=true in both arms. Sampling: temperature 0.6, top_p 0.95, top_k 0, min_p 0, repeat_penalty 1.0, presence_penalty 0, paired seed; parallel_tool_calls=false. Cap requests at 8192 completion tokens and trials at four assistant turns and 900 seconds. Disable compaction, agent retries, skills, project context, persistence, and unrelated extensions.

## Control and treatment

Control exposes Pi native read, edit, and write. Treatment exposes identical file tools plus the eight released standard Incise tools: table_edit, list_edit, section_edit, frontmatter_edit, table_get, md_tables, md_lists, md_outline. Set INCISE_PROFILE=standard. Preserve production descriptions, schemas, prompt metadata, and results. Default Pi system-prompt construction reflects active tools; this is part of the treatment. Both arms receive the same repo-relative fixture path, frozen instruction, and instruction to make only the requested change; preload neither document nor structural summary. Use fresh fixture copies. Confine all tools to the trial fixture without transforming in-bounds arguments or changing native schemas.

For exploratory reads only, both arms also receive report_table and an identical reporting instruction: submit full heading path, source columns, complete matching rows, matched count, and source total. Grade the last successful submitted report using check_table_read_result. This measures submitted answers rather than historical tool-selected rows; do not equate those scores.

## Preflight and ceilings

Verify model identity and native tool-call parsing using a purpose-built echo tool, including a second turn consuming its result and preserved reasoning. Verify actual provider payloads and active tool sets. Require binary/package 0.5.0 and Pi 1.0.4. Execute all 48 tasks through ideal calls in both arms on temporary copies. For control edits, construct desired bytes through the existing ideal operation, then apply with native edit. Treatment uses existing ideal Incise calls. Both submit reference reports through report_table on reads. Require 48/48 per arm. Check confinement against parent traversal, absolute outside paths, and symlink escapes. Transport probes are not efficacy evidence.

Preflight note, before scored outcomes: the frozen delete-install-macos ideal call predates explicit subtree confirmation. Its instruction says "including everything in it"; adapt only the ceiling call by adding subtree=true in both ideal executors. Task files, user instructions, grading, and sampled model calls remain unchanged.

Before sampling, recreate the same marked trial-directory pathname for every scored trial, so Pi does not reveal arm labels or random temporary-directory names in its cwd prompt. Keep transport-only echo/Pi probe records in the manifest. Report reasoning characters beside backend token counters, because a backend may expose reasoning text without a separate reasoning-token count.

## Endpoints and decision rule

Primary: correct final documents over 420 paired editing trials per arm, scored with unchanged grade.check_result predicates. Compare using two-sided exact McNemar, alpha 0.05. Report family correctness and Wilson intervals, harmful and destructive outcomes, unchanged refusals/errors, tool calls, turns, input/output/reasoning tokens when exposed, and elapsed time. Incise helps on this population if correctness improves significantly without an increase in observed harmful-edit count; otherwise report mixed or inconclusive evidence. Do not tune this run after smoke.

Always grade changed final bytes even after an agent error or timeout, with execution status recorded separately. Errors must not mask harmful edits. Unchanged non-transport failures count as failures. A read that changes its fixture is graded for damage before answer validation. Record off-target file changes/deletions as harmful.

## Stopping and records

Stop preflight on configuration or ceiling failure. Smoke may invalidate transport/harness settings, but valid model mistakes do not justify tuning. After valid smoke, finish the fixed population without efficacy-based early stopping. Permit one transport-only retry with the same seed; preserve both attempts. Do not retry refusals, malformed arguments, or incorrect edits. Exclude exhausted transport failures pairwise only when documents are unchanged; retain changed documents as outcomes.

Save new immutable manifest, raw JSONL, grades, and analysis under lfm3_1_7b_q8_20261113 in bench/results. Resume only manifest-matching records. Commit this plan before scored outcomes. Earlier model-specific findings remain current only under their original conditions; this run neither supersedes nor extends them. Latency is specific to runtime and concurrent machine load.
