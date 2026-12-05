"""Freeze full exposed Hermes regression after the paired entry-cell recovery."""
from pathlib import Path
import datetime, hashlib, json, subprocess
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p, value):
    with Path(p).open('x') as stream:
        json.dump(value, stream, indent=2); stream.write('\n')
gate = 'bench/results/mellum_entry_cell_focused_pair_v1_20261204.json'
bridge = 'bench/results/mellum_entry_cell_binding_v1_20261204/retained-pi-verification.json'
assert read(gate)['candidate_gate'] and read(bridge)['candidate_gate']
plan = read('bench/mellum_hermes_normal_v70_studio_20261204_plan.json')
name = 'mellum_hermes_normal_v72_studio_20261204'
path = Path('bench') / (name + '_plan.json')
target = Path('bench/results/mellum_declared_ambiguity_v23_20261204/ambiguity-targets.json')
freeze_path = Path('bench/results/mellum_studio_regression_freeze_v15_20261204.json')
plan.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='After paired entry-cell recovery, all36 Studio workflows across seeds4/5 preserve exact requested documents and factual completions at frozen source.',
    benchmark_impact='Complete exposed Hermes composition after entry-cell binding. Old Pi128 retained only by explicit version-matched historical-source audits and actual-reader no-effect bridge;not new calls. New independent qualification still required.',
    source_sha256={p: sha(p) for p in plan['source_sha256']},
    results={s: 'bench/results/' + name + '_' + s for s in ['cpu', 'live']},
    entry_verifications=[gate, bridge], ambiguity_targets=str(target),
    executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
    retained_pi_bridge=bridge,
    prior_attempt={'plan':'bench/mellum_hermes_normal_v70_studio_20261204_plan.json','reason':'CPU72 passed;zero actual calls. Entry-cell extension changes source and requires new complete cohort.'},
    scope='Full exposed Hermes Studio72,all36 workflows,seeds4/5. Not fresh/global RC. Explicit historical Pi bridge recorded separately.',
    stopping_rule='Full scripted72 and paired focused recovery plus retained Pi bridge before actual72. Inspect every full reply/document/check before continuing. Stop first wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No completed-case retries or source/decoding tuning.',
    limitations=[x for x in plan['limitations'] if not x.startswith('Pi40 unchanged')] + ['Pi40 and Pi45 old calls retained by explicit no-effect bridge;new independent6 required.'])
write(path,plan)
t=read('bench/results/mellum_declared_ambiguity_v22_20261204/ambiguity-targets.json')
t.update(plan=str(path),plan_sha256=sha(path),scope='Unchanged Studio ambiguity targets predeclared for fullHermes72;unchanged v8/v9 grading.')
target.parent.mkdir();write(target,t)
f=read('bench/results/mellum_entry_cell_focus_freeze_v1_20261204.json')
f.update(at=plan['at'],scope='Full exposed Hermes72 at frozen paired entry-cell source;explicit historical Pi128 bridge,not current source repinning.',source_commit=plan['executor_commit'],plans_sha256={str(path):sha(path)},source_union_sha256={p:sha(p) for p in f['source_union_sha256']})
write(freeze_path,f)
operator=Path('bench/results/mellum_hermes_normal_v72_operator_v1_20261204');operator.mkdir()
prior=Path('bench/results/mellum_hermes_normal_v70_operator_v1_20261204')
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','cpu-proof.py','admit.py']:
    s=(prior/filename).read_text().replace('v70_studio','v72_studio').replace('v70_operator','v72_operator').replace('Hermes70','Hermes72').replace('mellum-v70-review','mellum-v72-review').replace('mellum_studio_regression_freeze_v14','mellum_studio_regression_freeze_v15')
    if filename=='admit.py':
        s=s.replace("assert all(read(p)['candidate_gate'] for p in plan['entry_verifications'])", "assert all(read(p)['candidate_gate'] for p in plan['entry_verifications'])\nbridge_path=Path(plan['retained_pi_bridge']); bridge=read(bridge_path)\nassert bridge['historical_plans_byte_identical'] and bridge['actual_reader_requests_compared']==128 and bridge['binding_hash_address_selector_value_noop_results_equal']\nassert [v['pass'] for v in bridge['old_source_audits']]==[72,56]\nfor v in bridge['old_source_audits']:\n assert (Path(bridge['private_version_matched_root'])/v['plan']).read_bytes()==Path(v['plan']).read_bytes()")
        s=s.replace("report['pi_full_closeout_sha256'] = sha(prior)", "report['pi_full_closeout_sha256'] = sha(prior)\n    report['retained_pi_bridge_sha256'] = sha(bridge_path)\n    report['retained_pi_actual_calls'] = 128")
    (operator/filename).write_text(s)
print(json.dumps({'plan':str(path),'source_inputs':len(f['source_union_sha256']),'actual_model_calls':0}))
