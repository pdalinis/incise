"""Preregister complete exposed Hermes regression after labelled-row recovery."""
from pathlib import Path
import datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
 with Path(p).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
plan=read('bench/mellum_hermes_normal_v68_studio_20261204_plan.json');name='mellum_hermes_normal_v70_studio_20261204';p=Path('bench')/(name+'_plan.json')
target=Path('bench/results/mellum_declared_ambiguity_v22_20261204/ambiguity-targets.json');gate='bench/results/mellum_named_row_focused_entry_v1_20261204.json'
assert read(gate)['candidate_gate'] and not read(gate)['release_candidate_gate']
plan.update(name=name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
 hypothesis='After labelled-row focused2 passes,all36 Hermes Studio workflows across seeds4/5 preserve exact requested documents,including actual table-row membership,and produce factual completions at frozen source.',
 benchmark_impact='Complete Hermes composition regression after row-binding and wrong-family-refusal change;Pi40 retained under unchanged138-input bridge only. Exposed development regression,not independent content.',
 source_sha256={p:sha(p) for p in plan['source_sha256']},results={s:'bench/results/'+name+'_'+s for s in ['cpu','live']},entry_verifications=[gate],ambiguity_targets=str(target),
 control='Hermes68 passes12reviewed cases then material-add--s4 section-appends an orphan row outside Materials and falsely claims table insertion. Incorrect changed document and negative factual review retained.',
 prior_attempt={'plan':'bench/mellum_hermes_normal_v68_studio_20261204_plan.json','reason':'Real incorrect table document and false completion. New source requires new complete cohort.'},
 executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
 stopping_rule='Hermes69 scripted2 and actual2 must pass before full live entry. Full scripted72 before actual70. Every actual case waits for full reply/document/check review;stop first wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure. No completed-case retry or source/decoding tuning between cases/seeds.',
 case_order_declaration={'scope':'Fixed before full70 outcomes;all36 workflows and both seeds unchanged.','first_task':'material-add','then':'Remaining Hermes68 case order within each seed.','reason':'Expose last actual failure first without reducing or rewriting population.','timings':'Descriptive only;no controlled speed comparison.'})
plan['cases']=[c for seed in [4,5] for c in sorted([c for c in plan['cases'] if c['seed']==seed],key=lambda c:c['source_task_id']!='material-add')]
assert len(plan['cases'])==72 and len({c['source_task_id'] for c in plan['cases']})==36
write(p,plan)
t=read('bench/results/mellum_declared_ambiguity_v21_20261204/ambiguity-targets.json');t.update(plan=str(p),plan_sha256=sha(p),scope='Identical Studio ambiguity targets predeclared for fullHermes70;unchanged v8/v9 grading.');target.parent.mkdir();write(target,t)
f=read('bench/results/mellum_studio_regression_freeze_v13_20261204.json');f.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='New198-input epoch for labelled-row addition repair and fullHermes70. Pi40 source138 unchanged;prior global freezes historical.',source_commit=plan['executor_commit'],plans_sha256={str(p):sha(p),'bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json':sha('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')},source_union_sha256={p:sha(p) for p in f['source_union_sha256']});write('bench/results/mellum_studio_regression_freeze_v14_20261204.json',f)
operator=Path('bench/results/mellum_hermes_normal_v70_operator_v1_20261204');operator.mkdir();prior=Path('bench/results/mellum_hermes_normal_v68_operator_v1_20261204')
for name in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','cpu-proof.py','admit.py']:
 s=(prior/name).read_text().replace('v68_studio','v70_studio').replace('v68_operator','v70_operator').replace('Hermes68','Hermes70').replace('mellum-v68-review','mellum-v70-review').replace('mellum_studio_regression_freeze_v13','mellum_studio_regression_freeze_v14')
 (operator/name).write_text(s)
print(p)
