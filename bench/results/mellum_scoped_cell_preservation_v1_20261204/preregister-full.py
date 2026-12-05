"""Preregister the full Hermes population at scoped-cell preservation source."""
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

plan = read('bench/mellum_hermes_normal_v59_studio_20261204_plan.json')
name = 'mellum_hermes_normal_v61_studio_20261204'
planpath = Path('bench') / (name + '_plan.json')
target = Path('bench/results/mellum_declared_ambiguity_v18_20261204/ambiguity-targets.json')
gate = 'bench/results/mellum_scoped_cell_focused_entry_v1_20261204.json'
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='After complete scoped-cell preservation focused2 passes,all36 Hermes Studio workflows across seeds4/5 preserve exact requested bytes and factual completions at the frozen prepared-binding plus exact-native-patch source.',
    benchmark_impact='Composition-wide Hermes live regression required;Pi40 retained only under verified unchanged138-input bridge. Exposed Studio development content,not fresh qualification.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    entry_verifications=[gate], ambiguity_targets=str(target),
    control='Hermes58 scoped seed5 made no edit and falsely claimed success after malformed tool arguments;Hermes59 CPU stopped5/72,exit130,and no actual59 calls. Both retained,never qualification.',
    prior_attempt={'plan': 'bench/mellum_hermes_normal_v59_studio_20261204_plan.json',
        'reason': 'Required focused entry failed;partial scripted cohort stopped. New scoped-cell prepared source requires a new named full cohort.'},
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    stopping_rule='Focused Hermes60 actual2 and scripted2 must pass before entry. Full CPU72 before actual61. Every actual case waits for full factual/document/check review;stop first real wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No retries or source/task/decoding tuning between cases/seeds.',
    limitations=['Exposed Studio content and developer-known failures,not independent or developer-blind.',
        'Pi40 unchanged138-source bridge retains its72 reviewed passes,two declared punctuation adjudications and original raw grades.',
        'Scripted dispatch and private archive checks make zero model calls and do not establish accuracy.',
        'Exact alias and explicit safe-routed only;no auto or unrestricted-harness claim.',
        'All old failures and unused plans remain preserved. Original and independent qualification plus packages/docs/site/CI/publication still required.',
        'All36tasks and seeds4/5 retained. Review/adjudication criteria and auditors unchanged. Timings descriptive.'])
write(planpath, plan)
targets = read('bench/results/mellum_declared_ambiguity_v17_20261204/ambiguity-targets.json')
targets.update(plan=str(planpath), plan_sha256=sha(planpath),
    scope='Identical Studio ambiguity paths predeclared for full Hermes61; unchanged v8/v9 grading.')
target.parent.mkdir()
write(target, targets)
freeze = read('bench/results/mellum_studio_regression_freeze_v10_20261204.json')
freeze.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    scope='Current scoped-cell preservation source freeze for fullHermes61. Pi40 source138 unchanged and regraded;historical global198 freezes remain historical.',
    source_commit=plan['executor_commit'],
    plans_sha256={str(planpath): sha(planpath),
        'bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json': sha('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')},
    source_union_sha256={p: sha(p) for p in freeze['source_union_sha256']})
write('bench/results/mellum_studio_regression_freeze_v11_20261204.json', freeze)
operator = Path('bench/results/mellum_hermes_normal_v61_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v59_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py', 'cpu-proof.py', 'admit.py']:
    text = (prior / filename).read_text().replace('v59_studio', 'v61_studio').replace('v59_operator', 'v61_operator')
    text = text.replace('Hermes59', 'Hermes61').replace('mellum-v59-review', 'mellum-v61-review')
    text = text.replace('mellum_studio_regression_freeze_v10', 'mellum_studio_regression_freeze_v11')
    text = text.replace('Hermes exact-native-patch guard source', 'Hermes scoped-cell preservation and exact-patch source')
    (operator / filename).write_text(text)
print(json.dumps({'plan': str(planpath), 'cases': len(plan['cases']), 'entry_gate': gate}))
