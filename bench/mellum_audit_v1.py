"""Offline regrade and efficiency audit; issues no model requests."""
from collections import Counter
import copy
import json
import statistics

import armc
import mellum_firstpass_v1 as m


def main():
    plan = json.loads(m.PLAN.read_text())
    rows = [json.loads(s) for s in (m.BASE / 'raw.jsonl').read_text().splitlines()]
    requests = [json.loads(s) for s in (m.BASE / 'requests.jsonl').read_text().splitlines()]
    assert len(rows) == 108
    assert requests == [f for row in rows for f in row['transport']]
    assert len({(r['condition'], r['seed'], r['task_id']) for r in rows}) == 108
    assert all(not r['error'] for r in rows)
    for path, digest in plan['input_sha256'].items():
        assert m.sha(m.ROOT / path) == digest, path
    assert m.sha(plan['binary']) == plan['binary_sha256']
    armc._argv = m.guarded_argv
    armc.execute = m.checked_execute
    tasks = {t['id']: t for _, t in m.tasks()}
    for row in rows:
        task = tasks[row['task_id']]
        assert armc.grade_one(task, copy.deepcopy(row), plan['binary']) == (row['outcome'], row['detail'])
        assert m.replay(task, row, plan['binary']) == row['document_audit']
        for frame in row['transport']:
            assert frame['request']['model'] == plan['model']
            assert frame['response']['model'] == plan['model']
            assert frame['request']['seed'] == row['seed']
            for key, value in plan['sampling'].items():
                assert frame['request'][key] == value
    assert not armc.HASH_MISMATCHES
    by_condition = {}
    for condition in ('first_call', 'workflow'):
        chosen = [r for r in rows if r['condition'] == condition]
        groups = {'all': chosen, 'edits': [r for r in chosen if r['family'] != 'tables_read']}
        groups.update({fam: [r for r in chosen if r['family'] == fam] for fam in sorted({r['family'] for r in chosen})})
        by_condition[condition] = {k: m.summarize(v) for k, v in groups.items()}
        for key, chosen_group in groups.items():
            successes = sum(r['outcome'] == 'correct' for r in chosen_group)
            by_condition[condition][key]['completion_tokens_per_correct_task_including_failures'] = (
                sum(r['completion_tokens'] for r in chosen_group) / successes if successes else None)
            times = [f['response']['timings'] for r in chosen_group for f in r['transport']]
            by_condition[condition][key]['weighted_server_decode_tokens_per_second'] = (
                sum(t['predicted_per_second'] * t['predicted_ms'] for t in times)
                / sum(t['predicted_ms'] for t in times))
    timings = [f['response']['timings'] for f in requests]
    checks = [c for r in rows for c in r['receipts'] if c['phase'] == 'check']
    result = {'scope': 'New model screening; no historical claims superseded. No Pi/Hermes, retrieval or synthesis qualification.',
              'regraded_trials': len(rows), 'requests': len(requests), 'hash_replays_match': True,
              'by_condition': by_condition,
              'decode_rate_median_server': statistics.median(t['predicted_per_second'] for t in timings),
              'decode_rate_min_server': min(t['predicted_per_second'] for t in timings),
              'decode_rate_max_server': max(t['predicted_per_second'] for t in timings),
              'total_prompt_tokens': sum(f['response']['usage']['prompt_tokens'] for f in requests),
              'total_completion_tokens': sum(f['response']['usage']['completion_tokens'] for f in requests),
              'total_cached_tokens': sum(t.get('cache_n', 0) for t in timings),
              'total_new_prompt_tokens': sum(t['prompt_n'] for t in timings),
              'total_prefill_seconds': sum(t['prompt_ms'] for t in timings) / 1000,
              'checker_receipts_including_replays': len(checks),
              'checker_statuses': dict(Counter(c['report'].get('status', str(c['exit'])) for c in checks)),
              'checker_nonzero_exits': sum(c['exit'] != 0 for c in checks),
              'checker_findings': sorted({(f['code'], f['repair_class']) for c in checks
                                          for f in c['report'].get('findings', [])}),
              'incorrect_changed_documents': [{k: r[k] for k in ('condition', 'seed', 'task_id', 'outcome', 'document_audit')}
                  for r in rows if r['document_audit']['changed'] and r['document_audit']['document_outcome'] != 'correct'],
              'nonpassing_trials': [{k: r[k] for k in ('condition', 'seed', 'task_id', 'outcome', 'detail', 'tool_calls')}
                  for r in rows if r['outcome'] != 'correct'],
              'workflow_final_messages': [{'task_id': r['task_id'], 'outcome': r['outcome'], 'turns': r['turns']}
                  for r in rows if r['condition'] == 'workflow']}
    (m.BASE / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
    lines = ['Mellum 2.1 Instruct Q8 local Incise screening',
             'Apple M4, 24 GiB unified memory; llama.cpp b12770-21d37994c; GPU offload; 65,536 context.',
             'Existing compose_5 schema and frozen tasks; no model-specific routing or product changes.',
             '96 first-call trials = 48 tasks x 2 seeds. 12 preselected workflow probes, maximum 4 turns.',
             '126 model requests total. All 108 grades and resulting file hashes reproduced offline.',
             '', 'FIRST-CALL RESULTS (means include unsuccessful attempts)',
             'Family | Correct/attempts | Output tokens/task | Seconds/task']
    for family in ['tables', 'lists', 'sections', 'frontmatter', 'tables_read']:
        s = by_condition['first_call'][family]
        lines.append(f"{family} | {s['outcomes'].get('correct', 0)}/{s['trials']} | "
                     f"{s['mean_completion_tokens_per_task']:.1f} | {s['mean_wall_seconds_per_task']:.2f}")
    lines += ['', 'EDIT REQUESTS ONLY (table reads excluded)']
    for condition in ['first_call', 'workflow']:
        s = by_condition[condition]['edits']
        lines.append(f"{condition}: {s['outcomes'].get('correct', 0)}/{s['trials']} correct; "
                     f"{s['mean_completion_tokens_per_task']:.1f} output tokens/task; "
                     f"{s['mean_wall_seconds_per_task']:.2f} seconds/task; "
                     f"{s['weighted_server_decode_tokens_per_second']:.2f} weighted server decode tokens/second; "
                     f"{s['mean_prompt_tokens_per_task']:.0f} cumulative input tokens/task.")
    lines += ['', f"Median server-reported decode rate: {result['decode_rate_median_server']:.2f} tokens/second.",
              'The earlier analysis.json aggregate divides all predicted tokens by decode time; the server rate excludes the first token. Use weighted_server_decode_tokens_per_second for server-consistent comparisons.',
              'Wall time includes live model calls, host inspections, CLI execution and checker, excluding retrospective regrading.',
              'Warm serial prompt cache; context, task lengths and cache hits differ. No cold-start speed claim or paired cross-model comparison.',
              'Output tokens are per requested task, not per atomic tool call. Workflow counts include retries and final replies.',
              '8/84 first-call edit attempts and 1/11 workflow edits changed the document incorrectly.',
              'Workflow failures: promote-api and insert-nested-ratelimits; four-turn budget exhausted.',
              'Checker: 246 clean and 12 informational receipts including replays; no nonzero exits.',
              'Informational findings were existing ragged table alignment, explicit repair only; no reformatting performed.',
              'Checker success establishes structural validity, not the semantic correctness of the requested edit.',
              'No transport errors or truncated requests. No Pi/Hermes, retrieval, synthesis or comprehensive final-report factuality qualification.',
              'Prior model measurements remain current only within their original recorded scopes.',
              '', 'Assessment: practical speed for interactive, reviewed note maintenance; insufficient reliability for unattended knowledge-base restructuring.']
    (m.BASE / 'report.txt').write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('workflow_final_messages', 'nonpassing_trials')}, indent=2))


if __name__ == '__main__':
    main()
