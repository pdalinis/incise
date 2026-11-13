# LFM3 paired smoke report

## Status

The 96-slot smoke population finished on 2026-11-13 at 22:01 UTC (14:01 PST), after 306.6 minutes. There are 97 raw attempt records because one baseline trial was retried once. The smoke gate failed on that exhausted timeout, so the 960-trial primary comparison never started. The benchmark runner has exited; its dedicated model server remains healthy and idle.

## Exploratory findings

Across the 41 usable paired editing tasks, both arms were correct on 29/41 (70.7%). Eight pairs favored the baseline and eight favored Incise; exact McNemar p = 1.0. Harmful changed documents were 11/41 for the baseline and 9/41 with Incise; destructive outcomes were 2 and 1. These small exploratory counts do not establish a safety improvement.

By family, baseline versus Incise correctness was tables 3/6 versus 5/6, lists 9/9 versus 6/9, sections 9/15 versus 9/15, and frontmatter 8/11 versus 9/11. The ordered-renumbering list pair was excluded because its baseline exhausted the timeout. The six separately scored table-answer tasks were 0/6 versus 4/6. They use the campaign's common report_table submission format and are not directly comparable with historical tool-query scores.

Over usable editing pairs, mean elapsed time was 99.7 seconds for the baseline and 223.0 seconds with Incise. Mean completion tokens were 1176.6 versus 2214.5. Local runtime, workload, prompt size, and retained reasoning affect these costs. The initial table pair favored Incise, while the aggregate editing result is tied.

## Timeout diagnosis

The baseline add-item-ordered-renumber trial reached the 900-second worker limit on both attempts without changing its fixture. The harness recorded these as transport failures, as preregistered. Server logs show active generation rather than a connection failure: the first attempt was still generating at roughly 7052 output tokens when canceled; the retry was at roughly 3426. Throughput varied substantially. Preserve this classification and the excluded pair in the recorded run. A changed timeout or decoding policy requires a separately named, preregistered run; do not relax the failed gate or silently append primary trials.

## Records and limitations

Raw attempts: bench/results/lfm3_1_7b_q8_20261113_smoke.jsonl. Retained grades: bench/results/lfm3_1_7b_q8_20261113_smoke_graded.jsonl. Analysis: bench/results/lfm3_1_7b_q8_20261113_smoke_analysis.json. The manifest and preregistered plan preserve exact setup and hashes. Logs are under /private/tmp/incise-lfm3-20261113.

This is one smoke seed per task, excluded from the preregistered primary inference. The larger comparison remains unrun. The backend does not expose a separate reasoning-token count; zero recorded reasoning_tokens does not mean thinking was absent. The recorded n_turns can include an empty aborted assistant placeholder at the four-request cap; count provider_requests for actual inference turns. Earlier model-specific claims remain unchanged under their original conditions.
