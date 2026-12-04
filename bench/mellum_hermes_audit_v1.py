"""Replay a Mellum Hermes run and bind independent reply reviews to exact bytes."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import hermes_full as host

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audit(plan_path, reviews_path):
    plan = json.loads(plan_path.read_text())
    for name, expected in plan['source_sha256'].items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    assert digest(Path(plan['binary']).read_bytes()) == plan['binary_sha256']
    host.ROUTED_TABLE_TASKS |= {'get-whole-table', 'get-ordinal-table'}
    tasks = host.load_tasks()
    pool = ROOT / plan['results_dir']
    rows = [json.loads(s) for s in (pool / 'run.jsonl').read_text().splitlines()]
    names = [r['task_id'] for r in rows]
    assert len(set(names)) == len(names) and set(names) <= set(plan['tasks'])
    reviews = json.loads(reviews_path.read_text())
    indexed = {r['task_id']: r for r in reviews}
    assert len(indexed) == len(reviews) and set(indexed) == set(names)
    cases = []
    families = defaultdict(list)
    for row in rows:
        name = row['task_id']
        task = tasks[name]
        before = (ROOT / task['fixture']).read_text()
        after = row['final_document']
        assert digest(before.encode()) == row['initial_sha256'], name
        assert digest(after.encode()) == row['final_sha256'], name
        outcome, detail = host.grade_row(task, row, before, after)
        assert outcome == row['outcome'], (name, outcome, detail)
        document = host.check_result(task, before, after)[0] if before != after else None
        assert document == row.get('document_outcome'), name
        checked = False
        status = None
        for tool in row['tool_results']:
            value = tool.get('details') or {}
            verification = value.get('verification') or {}
            report = verification.get('report') or {}
            if (not tool.get('is_error') and verification.get('source') == 'incise-check'
                    and verification.get('verified') is True and verification.get('exitCode') == 0
                    and report.get('schema_version') == 1
                    and report.get('hash') == value.get('hash') == row['final_sha256']
                    and report.get('status') in {'clean', 'info', 'warning', 'error'}
                    and isinstance(report.get('findings'), list)
                    and isinstance(value.get('path'), str) and isinstance(report.get('path'), str)
                    and Path(value['path']).resolve() == Path(report['path']).resolve()):
                checked, status = True, report['status']
        review = indexed[name]
        assert review['reply_sha256'] == digest(row['final_content'].encode()), name
        assert type(review.get('factual_pass')) is bool and review.get('evidence', '').strip(), name
        complete = bool(row['final_content'].strip()) and not row.get('error') and row.get('exit_code') == 0
        check_pass = before == after or checked
        passed = outcome == 'correct' and complete and check_pass and review['factual_pass']
        result = {'task_id': name, 'family': row['family'], 'outcome': outcome,
                  'complete': complete, 'factual_pass': review['factual_pass'],
                  'final_check_pass': check_pass, 'check_status': status, 'pass': passed,
                  'incorrect_changed': before != after and document != 'correct', 'review': review}
        cases.append(result)
        families[row['family']].append(passed)
    complete_run = len(rows) == len(plan['tasks'])
    passing = sum(c['pass'] for c in cases)
    floors = all(sum(values) / len(values) >= .9 for values in families.values())
    return {'at': datetime.now(timezone.utc).isoformat(), 'plan': str(plan_path.relative_to(ROOT)),
            'scope': plan['scope'], 'source_hashes_match': True,
            'auditor_sha256': digest(Path(__file__).read_bytes()),
            'planned_trials': len(plan['tasks']), 'attempted_trials': len(rows), 'complete_run': complete_run,
            'unattempted': [name for name in plan['tasks'] if name not in names],
            'correct_file_outcomes': sum(r['outcome'] == 'correct' for r in rows),
            'factual_pass': sum(c['factual_pass'] for c in cases), 'pass': passing,
            'incorrect_changed': [c['task_id'] for c in cases if c['incorrect_changed']],
            'candidate_gate': complete_run and passing / len(rows) >= .95 and floors
                and not any(c['incorrect_changed'] for c in cases),
            'families': {key: {'n': len(values), 'pass': sum(values)} for key, values in families.items()},
            'mean_completion_tokens': sum(r['completion_tokens'] for r in rows) / len(rows),
            'mean_host_seconds': sum(r['elapsed_s'] for r in rows) / len(rows), 'cases': cases}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.plan.resolve(), args.reviews)
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
