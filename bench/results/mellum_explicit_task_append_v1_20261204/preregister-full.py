"""Preregister complete Hermes remeasurement after explicit task append repair."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

plan = read('bench/mellum_hermes_normal_v61_studio_20261204_plan.json')
name = 'mellum_hermes_normal_v65_studio_20261204'
planpath = Path('bench') / (name + '_plan.json')
target = Path('bench/results/mellum_declared_ambiguity_v20_20261204/ambiguity-targets.json')
gate = 'bench/results/mellum_task_append_focused_entry_v1_20261204.json'
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='After explicit task append focused2 passes,all36 Hermes Studio workflows across seeds4/5 preserve exact requested bytes,including tight-list layout,and produce factual completions at the frozen source.',
    benchmark_impact='Full composition Hermes regression after task grammar/refusal repair;Pi40 retained only under unchanged138-input bridge. Exposed development regression,not independent content.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    entry_verifications=[gate], ambiguity_targets=str(target),
    control='Hermes61 fifteen reviewed passes then task-add--s4 used section-append,adding an unwanted blank and loosening a tight list. Task text/location facts were accurate,factual reviewTrue;exact bytes failed. Historical failed pool remains failed.',
    prior_attempt={'plan': 'bench/mellum_hermes_normal_v61_studio_20261204_plan.json',
        'reason': 'Actual tight-to-loose formatting failure. New prepared task binding/refusal source requires a new complete cohort.'},
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    stopping_rule='Hermes64 focused scripted2 and actual2 must pass before full live entry. Full scripted72 before actual65. Every actual case waits for full reply/document/check review;stop first real wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No completed-case retry or product/source/decoding tuning between cases/seeds.',
    case_order_declaration={'scope': 'Fixed order before full65 outcomes;all36tasks and both seeds unchanged.',
        'first_task': 'task-add', 'then': 'Remaining Hermes61 case order within each seed.',
        'reason': 'Expose last actual failure first without reducing or rewriting the population.',
        'timings': 'Descriptive only,no controlled speed comparison.'})
plan['cases'] = [case for seed in [4, 5]
    for case in sorted([case for case in plan['cases'] if case['seed'] == seed],
                       key=lambda case: case['source_task_id'] != 'task-add')]
assert len(plan['cases']) == 72 and len({case['source_task_id'] for case in plan['cases']}) == 36
write(planpath, plan)
targets = read('bench/results/mellum_declared_ambiguity_v18_20261204/ambiguity-targets.json')
targets.update(plan=str(planpath), plan_sha256=sha(planpath),
    scope='Identical Studio ambiguity targets predeclared for full Hermes65;unchanged v8/v9 grading.')
target.parent.mkdir()
write(target, targets)
freeze = read('bench/results/mellum_studio_regression_freeze_v11_20261204.json')
freeze.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    scope='New198-input epoch for explicit task append repair and fullHermes65. Pi40 source138 unchanged;prior global freezes remain historical.',
    source_commit=plan['executor_commit'],
    plans_sha256={str(planpath): sha(planpath),
        'bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json': sha('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')},
    source_union_sha256={p: sha(p) for p in freeze['source_union_sha256']})
write('bench/results/mellum_studio_regression_freeze_v12_20261204.json', freeze)
operator = Path('bench/results/mellum_hermes_normal_v65_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v61_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py', 'cpu-proof.py', 'admit.py']:
    text = (prior / filename).read_text().replace('v61_studio', 'v65_studio').replace('v61_operator', 'v65_operator')
    text = text.replace('Hermes61', 'Hermes65').replace('mellum-v61-review', 'mellum-v65-review')
    text = text.replace('mellum_studio_regression_freeze_v11', 'mellum_studio_regression_freeze_v12')
    text = text.replace('Hermes scoped-cell preservation and exact-patch source', 'Hermes explicit task append and prior guard source')
    (operator / filename).write_text(text)
print(json.dumps({'plan': str(planpath), 'cases': len(plan['cases']), 'entry_gate': gate}))
