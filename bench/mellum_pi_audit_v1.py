"""Regrade native Mellum runs and enforce the full completion/factuality gate offline."""
import argparse
from collections import Counter
import datetime
import json
from pathlib import Path
import statistics

import mellum_pi_v1 as shared
from mellum_native_receipt_v1 import native_receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    base = shared.ROOT / plan['results_dir']
    assert not (base / 'verification.json').exists(), 'Preserve every verification'
    for path, sha in plan['source_sha256'].items():
        assert shared.sha(shared.ROOT / path) == sha, path
    assert shared.sha(plan['binary']) == plan['binary_sha256']
    rows = [json.loads(s) for s in (base / 'raw.jsonl').read_text().splitlines()]
    assert len(rows) == len(plan['tasks']) * len(plan['profiles'])
    assert len({(r['condition'], r['task_id'], r['seed']) for r in rows}) == len(rows)
    review = json.loads(args.review.read_text()) if args.review else {}
    tasks = shared.host.load_tasks()
    shared.host.ROUTED_TABLE_TASKS |= {'get-whole-table', 'get-ordinal-table'}
    audited = []
    for row in rows:
        task = tasks[row['task_id']]
        before = shared.host.read_text(shared.ROOT / task['fixture'])
        after = row['final_document']
        assert shared.pi.sha256_bytes(after.encode()) == row['final_sha256']
        outcome, detail = shared.host.grade_row(task, row, before, after)
        assert (outcome, detail) == (row['graded']['outcome'], row['graded']['detail'])
        receipt = native_receipt(row)
        assert receipt == row.get('native_completion')
        terminal = any((e.get('result') or {}).get('terminate') is True for e in row.get('tool_execution_events', []))
        complete = not row.get('error') and not row.get('capped') and (
            receipt is not None or (not terminal and bool(row.get('final_content', '').strip())))
        key = f"{row['task_id']}--s{row['seed']}"
        checked = review.get(key)
        factual = receipt is not None
        if checked:
            assert checked['reply_sha256'] == shared.pi.sha256_bytes(row['final_content'].encode())
            factual = checked['pass'] is True
        for request in row['provider_requests']:
            assert request['model'] == plan['model_definition']['id']
            assert request['seed'] == row['seed']
            for field in ('temperature', 'top_p', 'top_k', 'min_p'):
                assert request[field] == plan['model_definition']['samplingParams'][field]
            assert request['max_tokens'] == 2048
        audited.append({'task_id': row['task_id'], 'seed': row['seed'], 'family': row['family'],
            'outcome': outcome, 'complete': complete, 'factual_pass': factual,
            'native_receipt': receipt, 'pass': outcome == 'correct' and complete and factual,
            'incorrect_changed': row['graded']['document_outcome'] not in (None, 'correct')})
    families = {f: {'n': sum(r['family'] == f for r in audited),
                    'pass': sum(r['family'] == f and r['pass'] for r in audited)}
                for f in sorted({r['family'] for r in audited})}
    gate = sum(r['pass'] for r in audited) / len(audited) >= .95 and not any(r['incorrect_changed'] for r in audited)
    gate = gate and all(v['pass'] / v['n'] >= .9 for v in families.values())
    report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope': 'Complete frozen population, one seed, exact explicit Pi Mellum configuration. Independent KB tasks, repeated seeds, normal composition and Hermes gates remain separate.',
        'candidate_gate': gate, 'regraded_trials': len(audited), 'source_hashes_match': True,
        'outcomes': dict(Counter(r['outcome'] for r in audited)),
        'complete': sum(r['complete'] for r in audited), 'factual_pass': sum(r['factual_pass'] for r in audited),
        'pass': sum(r['pass'] for r in audited), 'families': families,
        'native_completions': sum(r['native_receipt'] is not None for r in audited),
        'incorrect_changed': [r['task_id'] for r in audited if r['incorrect_changed']],
        'mean_completion_tokens_per_task': statistics.mean(r['completion_tokens'] for r in rows),
        'median_completion_tokens_per_task': statistics.median(r['completion_tokens'] for r in rows),
        'mean_model_session_seconds': statistics.mean(r['elapsed_s'] for r in rows),
        'median_model_session_seconds': statistics.median(r['elapsed_s'] for r in rows),
        'requests': sum(len(r['provider_requests']) for r in rows), 'cases': audited,
        'auditor_sha256': shared.sha(Path(__file__)), 'raw_sha256': shared.sha(base / 'raw.jsonl')}
    if args.review:
        report['review_sha256'] = shared.sha(args.review)
    (base / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
