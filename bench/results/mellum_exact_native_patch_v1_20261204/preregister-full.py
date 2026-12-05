"""Preregister complete Hermes Studio remeasurement; retain Pi40 via source bridge."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
write = lambda p, value: Path(p).open('x').write(json.dumps(value, indent=2) + '\n')
beforepath = 'bench/mellum_hermes_normal_v55_studio_20261204_plan.json'
plan = read(beforepath)
focus = read('bench/mellum_hermes_normal_v58_exact_patch_20261204_plan.json')
name = 'mellum_hermes_normal_v59_studio_20261204'
planpath = Path('bench') / (name + '_plan.json')
gate = 'bench/results/mellum_exact_patch_focused_entry_v1_20261204.json'
targetpath = Path('bench/results/mellum_declared_ambiguity_v17_20261204/ambiguity-targets.json')
freeze_path = Path('bench/results/mellum_studio_regression_freeze_v10_20261204.json')
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='After exact-patch focused recovery passes, all36 Hermes Studio workflows across seeds4/5 use guarded structure edits and factual reports without native fuzzy corruption. Pi40 is retained only via its verified138-input no-effect bridge.',
    benchmark_impact='Composition-wide Hermes live remeasurement after native-patch refusal changes; full exposed development regression, not independent qualification. No Pi runtime source changed.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    host_sha256=focus['host_sha256'],
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    entry_verifications=[gate], ambiguity_targets=str(targetpath),
    scope='Full exposed Hermes Studio72,all36 workflows,seeds4/5,exact Mellum explicit safe-routed;not fresh or global RC. Pi40 component retained through unchanged-source bridge.',
    control='Hermes55 four reviewed passes then native context_aware fuzzy patch corrupted scoped-identity and falsely reported success. Historical stopped cohort is retained as failed.',
    prior_attempt={'plan': beforepath, 'reason': 'Real table corruption and false completion; new exact-patch source requires a complete new cohort, not resumption.'},
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    stopping_rule='CPU72 must pass before actual model calls; Hermes58 focused2 must pass and Pi40 no-effect bridge must verify. Every actual case waits for full reply/document/check review. Stop first real missing/wrong edit,factual/policy/check/runtime/host/cap/wire failure or declined review. No completed-case retry or product tuning between cases/seeds.',
    decision_rule='All72 scripted and actual workflows must pass exact whole-file oracle,structured and typed contracts,actual child final-hash checks,and factual review. Every family and seed passes; zero incorrect changed documents. Existing declared approval-wording adjudication may not mask any other defect.',
    case_order_declaration={'scope': 'Fixed order declared before this full cohort. All36 tasks and both seeds unchanged.',
        'first_task': 'scoped-identity', 'then': 'Remaining original Hermes55 order within each seed.',
        'reason': 'Expose the last real failure first; no population reduction.'})
plan['cases'] = [c for seed in [4, 5]
    for c in sorted([c for c in plan['cases'] if c['seed'] == seed],
                    key=lambda c: c['source_task_id'] != 'scoped-identity')]
assert len(plan['cases']) == 72 and len({c['source_task_id'] for c in plan['cases']}) == 36
write(planpath, plan)
targets = read('bench/results/mellum_declared_ambiguity_v15_20261204/ambiguity-targets.json')
targets.update(plan=str(planpath), plan_sha256=sha(planpath),
    scope='Same Studio ambiguity paths,predeclared for new complete Hermes59; unchanged v8/v9 grading.')
targetpath.parent.mkdir()
write(targetpath, targets)
freeze = read('bench/results/mellum_studio_regression_freeze_v9_20261204.json')
freeze.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    scope='New source freeze for Hermes59 full72. Pi40 source138 unchanged and regraded; do not claim the historical global198 freeze is unchanged.',
    source_commit=plan['executor_commit'],
    plans_sha256={str(planpath): sha(planpath),
        'bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json': sha('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')},
    source_union_sha256={p: sha(p) for p in freeze['source_union_sha256']})
write(freeze_path, freeze)
operator = Path('bench/results/mellum_hermes_normal_v59_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v55_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py', 'cpu-proof.py', 'admit.py']:
    text = (prior / filename).read_text().replace('v55_studio', 'v59_studio').replace('v55_operator', 'v59_operator')
    text = text.replace('Hermes55', 'Hermes59').replace('mellum-v55-review', 'mellum-v59-review')
    text = text.replace('mellum_studio_regression_freeze_v9', 'mellum_studio_regression_freeze_v10')
    text = text.replace('typed protected-key preservation source', 'Hermes exact-native-patch guard source')
    (operator / filename).write_text(text)
print(json.dumps({'plan': str(planpath), 'full_cases': 72, 'entry_gate_not_yet_produced': gate,
                  'source_freeze': str(freeze_path)}))
