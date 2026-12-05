"""Preregister scoped preservation recovery at the new Hermes-only source."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
oldpath = Path('bench/mellum_hermes_normal_v58_exact_patch_20261204_plan.json')
plan = json.loads(oldpath.read_text())
name = 'mellum_hermes_normal_v60_scoped_cell_20261204'
destination = Path('bench') / (name + '_plan.json')
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='Complete scoped-cell request resolves target identity and explicit preservation at one reader hash,then one prepared guarded setter completes with factual report across seeds4/5,avoiding malformed deferred schemas.',
    benchmark_impact='Hermes-only targeted recovery followed by complete composition regression. Exactly2 of144 existing Hermes request matches change;Pi138 source inputs unchanged and Studio72 retained only under explicit no-effect bridge.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    scope='Exposed scoped-cell preservation recovery2,seeds4/5,exact Mellum explicit Hermes safe-routed only;not full,fresh or RC.',
    decision_rule='Both CPU and actual cases must pass unchanged whole-file oracle,structured dispatch,actual child final-hash checks and factual review. Unique MaterialLinen row,OwnerNoor,Quantity3rolls and distinct Loan stock unchanged. No completed-case retry or source tuning.',
    control='Hermes58 first seed passed;second made no edit after malformed table arguments and refused rawpatch,then falsely claimed success. Guard protected bytes;recovery failed. All old outcomes retained.',
    prior_attempt={'plan': str(oldpath), 'reason': 'Real missing edit and false completion after native safety repair;new prepared-binding source requires a new focused cohort.'},
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    limitations=['Exposed developer-known case,not independent content or universal English support.',
        'CPU scripted dispatch is not model accuracy.',
        'Hermes-only binding;Pi source and measuredB1 unchanged. Full original and independent qualification still required.',
        'Exact-patch safety guard retained. Old Hermes59 preflight stopped5/72,exit130,and actual pool never started.',
        'No product,task,grader,decoding or source tuning within this cohort;timing descriptive.'])
assert len(plan['cases']) == 2
for field in ['source_sha256', 'host_sha256', 'fixture_sha256']:
    assert all(sha(p) == h for p, h in plan[field].items())
with destination.open('x') as handle:
    json.dump(plan, handle, indent=2)
    handle.write('\n')
operator = Path('bench/results/mellum_hermes_normal_v60_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v58_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py', 'admit.py']:
    text = (prior / filename).read_text().replace('v58_exact_patch', 'v60_scoped_cell').replace('v58_operator', 'v60_operator')
    text = text.replace('mellum-v58-review', 'mellum-v60-review').replace('Hermes58 exact-native-patch', 'Hermes60 scoped-cell-preservation')
    text = text.replace('mellum_exact_native_patch_v1_20261204', 'mellum_scoped_cell_preservation_v1_20261204')
    (operator / filename).write_text(text)
print(destination)
