"""Preregister exposed two-seed task append recovery before outcomes."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan = read('bench/mellum_hermes_normal_v60_scoped_cell_20261204_plan.json')
studio = read('bench/mellum_hermes_normal_v61_studio_20261204_plan.json')
name = 'mellum_hermes_normal_v64_task_append_20261204'
destination = Path('bench') / (name + '_plan.json')
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='Complete explicit unchecked task append binds actual unique list/items at one hash,uses one guarded list-add-item,and preserves the original tight-list bytes while producing factual completion across seeds4/5.',
    benchmark_impact='Hermes targeted task-append recovery followed by full composition regression. Parser/refusal reach changes2 of144 existing Hermes turns;Pi source138 and B1 unchanged,retaining Pi40 only under explicit no-effect bridge.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    cases=[case for case in studio['cases'] if case['source_task_id'] == 'task-add'],
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    scope='Exposed explicit-state task append recovery2,seeds4/5,exact Mellum explicit Hermes safe-routed;not full,fresh or RC.',
    control='Hermes61 fifteen reviewed passes then task-add--s4 appends checkbox through section-append,adding blank and loosening list. Task facts were accurate;wrong document bytes failed quality. Retain failed cohort and factualTrue review.',
    prior_attempt={'plan': 'bench/mellum_hermes_normal_v61_studio_20261204_plan.json',
        'reason': 'Real formatting/preservation failure;new source focused trial,not resumption or overwrite.'},
    decision_rule='Both scripted and actual cases must match exact full-document oracle,existing tight spacing,nesting,unchecked state and unrelated bytes;use structured list mutation,actual child final-hash check and factual review. No completed-case retry or source tuning.',
    stopping_rule='CPU2 must pass and source/runtime/confinement admission must be committed before actual calls. Review every complete reply,full diff and actual checks;stop first wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No tuning between cases/seeds.',
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    limitations=['Developer-known exposed failure and content;not independent or developer-blind.',
        'Checked/unchecked grammar is bounded;ordinary guarded tools remain fallback for unsupported complete requests.',
        'CPU and archive checks make zero model calls and do not establish model accuracy.',
        'Pi40 retained via exact unchanged-source bridge only;full original/fresh qualification and final release gates remain.',
        'Hermes61 failed and old futureH62/H63/aggregatev3 cannot qualify changed source. All previous evidence preserved.'])
assert len(plan['cases']) == 2 and [c['seed'] for c in plan['cases']] == [4, 5]
for field in ['source_sha256', 'host_sha256', 'fixture_sha256']:
    assert all(sha(p) == h for p, h in plan[field].items())
with destination.open('x') as stream:
    json.dump(plan, stream, indent=2)
    stream.write('\n')
operator = Path('bench/results/mellum_hermes_normal_v64_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v60_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py', 'admit.py']:
    text = (prior / filename).read_text().replace('v60_scoped_cell', 'v64_task_append').replace('v60_operator', 'v64_operator')
    text = text.replace('mellum-v60-review', 'mellum-v64-review').replace('Hermes60 scoped-cell-preservation', 'Hermes64 explicit-task-append')
    text = text.replace('mellum_scoped_cell_preservation_v1_20261204', 'mellum_explicit_task_append_v1_20261204')
    (operator / filename).write_text(text)
print(destination)
