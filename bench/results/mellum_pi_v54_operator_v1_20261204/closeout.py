"""Record either outcome of the one corrected-registry warm diagnostic."""
from pathlib import Path
import datetime, hashlib, json, sys
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath = Path('bench/mellum_pi_kb_v54_registry_control_20261204_plan.json')
plan = read(planpath)
pool = Path(plan['results_dir'])
rows = [json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
assert len(rows) == 1
row = rows[0]
reviewpath = pool/f"review-{row['task_id']}--s{row['seed']}.json"
review = read(reviewpath)
terminal = read(pool/'run-review-terminal.json')
assert review['raw_prefix_sha256'] == sha(pool/'raw.jsonl')
assert len(sys.argv) == 2
process_exit = int(sys.argv[1])
assert process_exit == (0 if review['continue'] else 1)
assert terminal['reviewed_cases'] == ([f"{row['task_id']}--s{row['seed']}"] if review['continue'] else [])
assert (terminal['stopped'] is None) == review['continue']
assert all(sha(p) == h for p,h in plan['source_sha256'].items())
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'One exposed corrected-registry warm control; its original restricted-registry failure remains. Neither outcome qualifies a release.',
    'planned': 1, 'recorded': 1, 'strict_review_passes': int(review['continue']),
    'mechanical_pass': row['mechanical_pass'], 'factual_pass': review['factual_pass'],
    'incorrect_changed': row['incorrect_changed'], 'process_exit': process_exit,
    'process_exit_source': 'Operator-supplied collected tool terminal exit, corroborated by strict review and unchanged controller terminal.',
    'plan_sha256': sha(planpath), 'raw_sha256': sha(pool/'raw.jsonl'),
    'review_sha256': sha(reviewpath), 'producer_sha256': sha(__file__),
    'candidate_gate': False, 'release_candidate_gate': False,
}
with (pool/'closeout.json').open('x') as stream:
    json.dump(report,stream,indent=2); stream.write('\n')
print(json.dumps(report))
