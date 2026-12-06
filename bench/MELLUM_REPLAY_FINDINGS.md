# Mellum replay diagnostics and early plan experiments

Dated 6 December 2026. These are exploratory diagnostics, not qualification results. They record what was learned while deciding how to continue after the Mellum 2.1 developer preview, and the tools that produced it. The preregistered plan and consensus work that followed is reported separately in [PLAN_CONSENSUS_FINDINGS.md](PLAN_CONSENSUS_FINDINGS.md).

## Why replay

Mellum development reran whole workflows after each change: about 80 plan versions, each a long run yielding one pass/fail bit per workflow. Every retained Pi raw pool records the exact provider request for every turn, so a single decision can be resampled many times in seconds instead.

## Turn-level replay of three retained failures

`replay_turn_sample.py` resamples one retained request from `results/mellum_reference_replays_v1_20261204/` 20 times (seeds 1000–1019, `stream=false`) and classifies each response without executing tools. Each treatment changes exactly one thing at the failing turn. Mellum 2.1 Instruct Q8, the recorded llama.cpp build and the recorded sampling unless noted.

| Failure | Control | Treatment | Result |
| --- | --- | --- | --- |
| `review-level`: extra mutation after the request was complete | 17/20 bad | receipt names the moved descendant ("Details moved with it, from level 6 to level 5") | 0/20 bad |
| | | drop "Complete any remaining requested steps" only | 3/20 bad |
| | | greedy decoding | 20/20 bad |
| `two-paragraphs`: false completion after a stale refusal | 20/20 bad (13 false claims, 7 length cap) | refusal says the call ran in parallel and that "Links reviewed." has not been added | 1/20 claims done |
| `reopen-selection`: "reopen" as a new item | 9/20 add an item immediately | greedy decoding | 20/20 inspect first (outcome after inspection not measured) |

With both appends succeeding (a simulated serialized host), 12/20 replies still ran to the 2,048-token cap in a degenerate loop that never emitted the end-of-turn token. Mitigations on that context: a `</final_answer>` stop string 7/20 capped, DRY multiplier 0.8 16/20, repeat penalty 1.1 5/20. Across all retained Mellum Pi pools only 8 of about 6,000 provider turns ended at the length cap, so the loop is real but rare.

## Decision-point bank

`replay_bank_build.py` turns every provider turn in `results/mellum_pi_kb*/**/raw.jsonl` into a replayable entry: 261 pools, 1,193 workflows, 185 tasks, 3,036 unique requests (2,679 from passing workflows, 101 heuristic suspect turns in failing workflows, 256 other turns in failing workflows; 82 duplicates removed, 28 workflows skipped for mismatched turn counts). Suspect turns are chosen per failure class (for example every successful mutation in a workflow that produced an incorrect document) and the reason is recorded for audit.

`replay_bank_sample.py` and `replay_bank_analyze.py` resample entries and score agreement with the recorded action:

- Passing turns (noise floor): the same tools in 125/130 resamples (96%, 95% CI 91–98%).
- Suspect turns: the same tools in 347/404 (86%, 82–89%).
- 84 of 101 suspect decisions repeated in at least three of four resamples: 45/51 successful mutations in incorrect documents, 15/22 final turns with the change missing, 15/18 actions taken instead of asking, 7/8 final turns without a reply.

Mellum's failures were therefore systematic responses to their context rather than sampling noise, spread over 45 tasks. Reruns and seed changes could not remove them; only changing what the model sees, or moving the decision out of the model, could. This is the evidence behind stopping the Mellum qualification.

## Single-response plan versus tools

`single_response_plan_vs_tools.py` gives the model one document and one request from the `synthetic/mellum-kb-*` cases and scores the single response by applying it with the Python oracle and comparing the expected SHA-256. Arms: canonical `incise schema` tools, per-action tools with document grounding removed, a free-text plan, and a grammar-grounded plan (`response_format` with the document's addresses as enums). Gemma 4 26B-A4B at the server's sampling defaults; one or two seeds per case.

| Set (Gemma 4) | `tools` | Grounded plan |
| --- | --- | --- |
| first 90 cases, design iterations | 74–78% | 87%, then 91% after fixes on those cases |
| held-out 90 × 2 seeds | 75%, 29 incorrect | 88%, 22 incorrect |
| held-out 90 × 2 seeds, after two schema fixes | 76%, 24 incorrect | 94%, 10 incorrect |
| last 86 × 2 seeds | 78%, 26 incorrect | 89%, 15 incorrect |

MiniCPM5 2B on the first 90 cases showed no gain (tools 67% with 14 incorrect, grounded plan 60% with 19); its errors were wrong choices such as removing a list item for "delete the row", which constrained output cannot prevent. Each held-out set became exposed once its failures were inspected, so later sets were needed; this is the pattern the preregistered fresh-cohort runs then measured directly.

Two transport findings carried into the Pi profiles: llama.cpp enforced enum values in Gemma 4 tool-call arguments but not the `anyOf` structure, while `response_format` enforced the full schema; and a grammar-forced enum chose a wrong existing target when the user named one that did not exist, so a plan needs an explicit ask path.

## Reusing the tools for another model

1. Run a small Pi cohort once with recorded provider requests and build the bank (`INCISE_REPLAY_BANK` selects where; it is regenerable and never committed).
2. Measure the noise floor and suspect reproducibility before changing anything. Systematic failures call for host or schema changes; non-systematic ones may yield to sampling.
3. Express candidate host-text changes as `--subst` pairs and score them against the systematic suspects and a sample of passing turns before any workflow run.
4. Confirm a winning change on a fresh, sealed cohort under a committed preregistration.
