"""Explicit pre-execution correction of stale human scheduling metadata."""
from pathlib import Path
import datetime
import hashlib
import json
import shutil

out = Path(__file__).resolve().parent / 'metadata-erratum-v1'
assert not out.exists()
out.mkdir()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
paths = [Path('bench/mellum_hermes_normal_v62_original_20261204_plan.json'),
    Path('bench/mellum_hermes_normal_independent5_v63_20261204_plan.json'),
    Path('bench/results/mellum_declared_ambiguity_v19_20261204/ambiguity-targets.json'),
    Path('bench/results/mellum_original_regression_freeze_v2_20261204.json'),
    Path('bench/results/mellum_independent5_qualification_freeze_v2_20261204.json')]
old = {}
for path in paths:
    old[str(path)] = sha(path)
    shutil.copyfile(path, out / path.name)
for index, path in enumerate(paths[:2]):
    plan = read(path)
    assert all(not Path(pool).exists() for pool in plan['results'].values()), 'No correction after execution'
    before = json.loads(json.dumps(plan))
    if index == 0:
        plan['scheduling'] = ('Only after complete original Pi43 actual56 success start original Hermes62 CPU72 then actual72turns. '
            'All64cases including8resumed follow-ups required. Actual model hosts serial;CPU/I/O overlap allowed,timings descriptive.')
    else:
        plan['scheduling'] = ('Only after complete independent Pi44 actual72 success start Hermes63 CPU72 then actual72. '
            'Same product source across all cohorts,hosts and seeds;no retries/tuning. Actual hosts serial;CPU/I/O overlap means timings descriptive.')
        plan['case_order_declaration'] = {
            'scope': 'Existing independent5 actual case-list order,unchanged by this metadata correction.',
            'ordered_case_ids': [case['id'] for case in plan['cases']],
            'reason': 'Inherited Studio task labels described another corpus;the existing independent5 cases remain authoritative and byte-identical.',
            'timings': 'Descriptive only,no controlled speed comparison.'}
    assert all(plan[key] == value for key, value in before.items()
               if key not in ['scheduling', 'case_order_declaration'])
    path.write_text(json.dumps(plan, indent=2) + '\n')
targets = read(paths[2])
targets['plan_sha256'] = sha(paths[1])
paths[2].write_text(json.dumps(targets, indent=2) + '\n')
for path, planpath in zip(paths[3:], paths[:2]):
    freeze = read(path)
    assert str(planpath) in freeze['plans_sha256']
    freeze['plans_sha256'][str(planpath)] = sha(planpath)
    path.write_text(json.dumps(freeze, indent=2) + '\n')
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Explicit pre-execution human-metadata erratum only;all prior bytes archived here. No runtime/task/source/corpus/oracle/decoding/grader changes.',
    'reason': 'New H62/H63 plans inherited prose naming old Pi41/H56 and Pi42/H57,plus unrelated Studio order labels. Executable entry paths and case arrays were already correct.',
    'old_sha256': old, 'new_sha256': {str(p): sha(p) for p in paths},
    'execution_pools_absent_verified': True, 'pi43_pi44_plans_and_completed_CPU_unchanged': True,
    'actual_model_calls': 0, 'candidate_gate': False}
with (out / 'erratum.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'explicit_metadata_erratum': True, 'future_execution_pools_absent': True,
                  'task_case_bytes_unchanged': True}))
