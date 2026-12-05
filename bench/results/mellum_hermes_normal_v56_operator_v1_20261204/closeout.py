"""Run after collecting terminal0 from all64 original cases and72 turns."""
from pathlib import Path
import datetime
import hashlib
import json
import sys

sys.path.insert(0, 'bench')
import mellum_hermes_normal_audit_v8 as auditor

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath = Path('bench/mellum_hermes_normal_v56_original_20261204_plan.json')
plan = json.loads(planpath.read_text())
pool = Path(plan['results']['live'])
summary = json.loads((pool / 'summary.json').read_text())
assert summary['recorded_turns'] == 72 and summary['stopped'] is None
rows = list(map(json.loads, (pool / 'raw.jsonl').read_text().splitlines()))
assert len(plan['cases']) == 64 and len(rows) == 72
assert [(r['case_id'], r['turn']) for r in rows] == [(c['id'], i) for c in plan['cases'] for i in range(1, len(c['turns']) + 1)]
reviews = []
for case in plan['cases']:
    decision = json.loads((pool / ('review-' + case['id'] + '.json')).read_text())
    assert decision['continue'] and len(decision['turn_reviews']) == len(case['turns'])
    for review in decision['turn_reviews']:
        row = next(r for r in rows if (r['case_id'], r['turn']) == (case['id'], review['turn']))
        assert review['factual_pass'] and review['row_sha256'] == auditor.row_digest(row)
        assert review['reply_sha256'] == auditor.digest(row['final_content'])
        reviews.append(review)
reviewpath = pool / 'manual-reply-reviews.json'
with reviewpath.open('x') as stream:
    json.dump(reviews, stream, indent=2)
    stream.write('\n')
verified = auditor.audit(planpath.resolve(), 'live', reviewpath)
assert verified['n'] == verified['pass'] == 72 and verified['execution_gate'] and verified['candidate_gate']
assert all(v['n'] == v['pass'] for v in verified['families'].values())
assert all(v['n'] == v['pass'] for v in verified['seeds'].values())
with (pool / 'verification.json').open('x') as stream:
    json.dump(verified, stream, indent=2)
    stream.write('\n')
freeze = json.loads(Path('bench/results/mellum_original_regression_freeze_v1_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
assert sum(bool(r['resumed_session_id']) for r in rows) == 8
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Completed original exposed Atlas normal-Hermes regression at frozen current typed-preservation source. Every actual reply/whole result individually reviewed;not fresh or global RC qualification.',
          'plan': str(planpath), 'plan_sha256': sha(planpath), 'process_exit': 0,
          'n': 72, 'pass': 72, 'cases': 64, 'manual_reviews': len(reviews), 'resumed_turns': 8,
          'actual_provider_requests': sum(len(r['provider_requests']) for r in rows),
          'workflow_adjudications': sum('workflow_adjudication' in r for r in reviews),
          'source_union_verified': len(freeze['source_union_sha256']), 'incorrect_changed_documents': [],
          'raw_sha256': sha(pool / 'raw.jsonl'), 'verification_sha256': sha(pool / 'verification.json'),
          'component_candidate_gate': True, 'candidate_gate': False,
          'timing_scope': 'Descriptive child times only;CPU/I/O may overlap,actual model hosts serial.',
          'remaining': 'New independent qualification,final version/source bridge,docs/site/platform CI and publication.'}
with (pool / 'closeout.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
