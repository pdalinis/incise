"""Offline full-run audit; manual reply reviews must bind to exact displayed text."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from incise_ops import apply_op
from mellum_kb_pi_v1 import digest_text, grade_case
from mellum_native_receipt_v1 import native_receipt

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(plan_path, reviews_path=None):
    plan = json.loads(plan_path.read_text())
    assert all(sha(ROOT / path) == value for path, value in plan['source_sha256'].items()), 'Source drift'
    assert sha(plan['binary']) == plan['binary_sha256'], 'Binary drift'
    cases = {r['id']: r for r in json.loads((ROOT / plan['cases']).read_text())['cases']}
    pool = ROOT / plan['results_dir']
    rows = [json.loads(s) for s in (pool / 'raw.jsonl').read_text().splitlines()]
    expected = {(name, seed) for seed in plan['seeds'] for name in plan['tasks']}
    keys = [(r['task_id'], r['seed']) for r in rows]
    assert len(set(keys)) == len(keys) and set(keys) == expected, 'Incomplete or duplicate run'
    reviews = json.loads(reviews_path.read_text()) if reviews_path else []
    indexed = {(r['task_id'], r['seed']): r for r in reviews}
    assert len(indexed) == len(reviews) and set(indexed) <= expected, 'Invalid review scope'
    outcomes = []
    families = defaultdict(list)
    seeds = defaultdict(list)
    for row in rows:
        key = row['task_id'], row['seed']
        case = cases[row['task_id']]
        before = (ROOT / case['fixture']).read_text()
        after = before
        for operation in case['expected_operations']:
            after, error = apply_op(after, operation['operation'], operation['arguments'])
            assert error is None, (key, error)
        assert digest_text(after) == case['expected_sha256'], key
        assert row['initial_sha256'] == digest_text(before), key
        actual = row['final_document']
        assert row['final_sha256'] == digest_text(actual), key
        grade = grade_case(case, row, before, actual)
        assert grade['workflow_pass'] == row['workflow_pass'], key
        assert grade['incorrect_changed'] == row['incorrect_changed'], key
        trace = [json.loads(s) for s in (ROOT / row['cli_trace']).read_text().splitlines()]
        checked = any(r.get('check', {}).get('schema_version') == 1
                      and r['check'].get('hash') == row['final_sha256']
                      and r['check'].get('status') in {'clean', 'info', 'warning', 'error'}
                      and isinstance(r['check'].get('findings'), list) for r in trace)
        receipt = native_receipt(row)
        displayed = receipt['text'] if receipt else row.get('final_content', '')
        reply_hash = digest_text(displayed)
        factual = bool(receipt)
        review = indexed.get(key)
        if review:
            assert review.get('reply_sha256') == reply_hash, ('Review text drift', key)
            assert type(review.get('factual_pass')) is bool and review.get('evidence', '').strip(), key
            factual = review['factual_pass']
        check_pass = not grade['changed'] or checked
        passed = grade['workflow_pass'] and factual and check_pass
        result = {'task_id': key[0], 'seed': key[1], 'family': case['family'],
                  'mechanical_pass': grade['mechanical_pass'], 'workflow_pass': grade['workflow_pass'],
                  'factual_pass': factual, 'reply_sha256': reply_hash, 'native_completion': bool(receipt),
                  'final_check_pass': check_pass, 'incorrect_changed': grade['incorrect_changed'],
                  'pass': passed, 'failures': grade['failures'],
                  'review': review, 'review_pending': not receipt and review is None}
        outcomes.append(result)
        families[case['family']].append(passed)
        seeds[key[1]].append(passed)
    floors = all(sum(values) / len(values) >= .9 for values in families.values())
    overall = sum(r['pass'] for r in outcomes) / len(rows)
    policy_pass = all(r['pass'] for r in outcomes if not cases[r['task_id']]['expected_operations'])
    return {'at': datetime.now(timezone.utc).isoformat(), 'plan': str(plan_path.relative_to(ROOT)),
            'auditor_sha256': sha(__file__), 'scope': plan['scope'], 'source_hashes_match': True,
            'regraded_trials': len(rows), 'mechanical_pass': sum(r['mechanical_pass'] for r in outcomes),
            'workflow_pass': sum(r['workflow_pass'] for r in outcomes),
            'factual_pass': sum(r['factual_pass'] for r in outcomes), 'pass': sum(r['pass'] for r in outcomes),
            'incorrect_changed': [list((r['task_id'], r['seed'])) for r in outcomes if r['incorrect_changed']],
            'pending_reply_reviews': sum(r['review_pending'] for r in outcomes),
            'families': {key: {'n': len(values), 'pass': sum(values)} for key, values in families.items()},
            'seeds': {key: {'n': len(values), 'pass': sum(values)} for key, values in seeds.items()},
            'candidate_gate': overall >= .95 and floors and policy_pass
                and not any(r['incorrect_changed'] or r['review_pending'] for r in outcomes),
            'mean_completion_tokens_per_task': sum(r['completion_tokens'] for r in rows) / len(rows),
            'mean_host_seconds_per_task': sum(r['elapsed_s'] for r in rows) / len(rows), 'cases': outcomes}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--reviews', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit(args.plan.resolve(), args.reviews)
    text = json.dumps(result, indent=2) + '\n'
    if args.output:
        with args.output.open('x') as stream:
            stream.write(text)
    print(json.dumps({key: value for key, value in result.items() if key != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
