"""Operator decisions for source-frozen full72 normal-Hermes cohort; caller must inspect every turn first."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()/'bench'))
from mellum_hermes_normal_audit_v9 import audit_row, row_digest, digest, load_targets

parser = argparse.ArgumentParser()
parser.add_argument('case_id')
parser.add_argument('--reviews', type=Path, required=True,
    help='JSON list with turn, reply_sha256, row_sha256, factual_pass and specific evidence per turn')
args = parser.parse_args()
plan_path = Path('bench/mellum_hermes_normal_v46_repeated_clarification_20261204_plan.json')
plan = json.loads(plan_path.read_text())
pool = Path(plan['results']['live'])
target_path = Path(plan['ambiguity_targets'])
targets = load_targets(plan_path, target_path)
assert (pool/'plan.json').read_bytes() == plan_path.read_bytes(), 'Plan drift'
pending = json.loads((pool/f'awaiting-{args.case_id}.json').read_text())
assert hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest() == pending['raw_prefix_sha256'], 'Review prefix changed'
case = next(c for c in plan['cases'] if c['id'] == args.case_id)
rows = [json.loads(l) for l in (pool/'raw.jsonl').read_text().splitlines()]
assert rows[-1]['case_id'] == args.case_id
selected = [r for r in rows if r['case_id'] == args.case_id]
assessments = json.loads(args.reviews.read_text())
assert len(selected) == len(case['turns']) == len(assessments)
assert {r['turn'] for r in selected} == set(range(1, len(case['turns'])+1))
by_turn = {a['turn']: a for a in assessments}
assert len(by_turn) == len(assessments) and set(by_turn) == set(range(1, len(case['turns'])+1))
reviews, outcomes = [], []
for row in selected:
    assessment = by_turn[row['turn']]
    assert set(assessment) in ({'turn','reply_sha256','row_sha256','factual_pass','evidence'}, {'turn','reply_sha256','row_sha256','factual_pass','evidence','workflow_adjudication'})
    assert assessment['reply_sha256'] == digest(row['final_content']), 'Reply fingerprint mismatch'
    assert assessment['row_sha256'] == row_digest(row), 'Full row fingerprint mismatch'
    assert type(assessment['factual_pass']) is bool and assessment['evidence'].strip()
    review = {'case_id': args.case_id, **assessment}
    outcome = audit_row(row, case, case['turns'][row['turn']-1], review, targets.get((args.case_id, row['turn'])))
    reviews.append(review)
    outcomes.append(outcome)
auditor_path = Path(plan['auditor'])
assert str(auditor_path) == 'bench/mellum_hermes_normal_audit_v9.py'
auditor_sha = hashlib.sha256(auditor_path.read_bytes()).hexdigest()
assert auditor_sha == plan['source_sha256'][str(auditor_path)]
decision = {**pending, 'auditor': str(auditor_path), 'auditor_sha256': auditor_sha,
            'grading_declaration': str(target_path), 'grading_declaration_sha256': hashlib.sha256(target_path.read_bytes()).hexdigest(),
            'continue': all(o['pass'] for o in outcomes), 'turn_reviews': reviews,
            'turn_outcomes': [{'turn': o['turn'], 'pass': o['pass'], 'failures': o['failures']} for o in outcomes]}
with (pool/f'review-{args.case_id}.json').open('x') as f:
    f.write(json.dumps(decision, indent=2)+'\n')
print(json.dumps({'case_id': args.case_id, 'continue': decision['continue'], 'turns': decision['turn_outcomes']}))
