"""Validate complete scripted Hermes79 after collecting its terminal exit0."""
from pathlib import Path
import datetime
import hashlib
import json
import sys

sys.path.insert(0, 'bench')
import mellum_hermes_normal_audit_v8 as historical
import mellum_hermes_normal_audit_v9 as auditor

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath = Path('bench/mellum_hermes_normal_independent7_v79_20261204_plan.json')
plan = json.loads(planpath.read_text())
pool = Path(plan['results']['cpu'])
summary = json.loads((pool / 'summary.json').read_text())
assert summary['recorded_turns'] == 72 and summary['actual_provider_requests'] == 0 and summary['stopped'] is None
old = historical.audit(planpath.resolve(), 'cpu', None)
verified = auditor.audit(planpath.resolve(), 'cpu', None, Path(plan['ambiguity_targets']))
assert old['n'] == old['pass'] == verified['n'] == verified['pass'] == 72
assert old['execution_gate'] and verified['execution_gate'] and not verified['candidate_gate']
freeze = json.loads(Path('bench/results/mellum_independent7_qualification_freeze_v1_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
for name, report in [('verification-v8.json', old), ('verification.json', verified)]:
    with (pool / name).open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Complete actual normal-host scripted preflight only;terminal0 collected,no actual model calls or model accuracy claim.',
          'process_exit': 0, 'n': 72, 'pass': 72, 'source_union_verified': len(freeze['source_union_sha256']),
          'actual_model_calls': 0, 'candidate_gate': False, 'execution_gate': True,
          'verification_sha256': sha(pool / 'verification.json'), 'producer_sha256': sha(__file__)}
with (pool / 'closeout.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
