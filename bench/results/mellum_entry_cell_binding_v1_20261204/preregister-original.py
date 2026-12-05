"""Register unchanged original Hermes population at entry-cell source."""
from pathlib import Path
import ast,datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    with Path(p).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
prior=read('bench/mellum_hermes_normal_v62_original_20261204_plan.json')
plan=json.loads(json.dumps(prior));name='mellum_hermes_normal_v73_original_20261204'
path=Path('bench')/(name+'_plan.json');freeze='mellum_original_regression_freeze_v3_20261204.json'
plan.update(name=name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_sha256={p:sha(p) for p in prior['source_sha256']},results={s:'bench/results/'+name+'_'+s for s in ['cpu','live']},executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),entry_verifications=['bench/results/mellum_hermes_studio_entry_v1_20261204.json'],scope='Unchanged original exposed Atlas72turns/64cases including8resumed at paired entry-cell source;not independent or globalRC.',prior_unused_protocol={'plan':'bench/mellum_hermes_normal_v62_original_20261204_plan.json','reason':'Zero actual calls;predates later Hermes repairs. New complete source-matched run required.'},benchmark_impact='Full original Hermes composition at current source. Exact cases,fixtures,decoding,seeds,oracles andv8auditor retained. OldPi56retained under explicit no-effect bridge;no regrading or retries.',source_epoch_declaration='Entry-cell source frozen before independent6authoring;no product tuning after seal.',scheduling='CPU may overlap Pi48 actual. Actual originalHermes73 only after completedHermes72Studio;one actual model host at a time.',retained_pi_bridge='bench/results/mellum_entry_cell_binding_v1_20261204/retained-pi-verification.json')
assert plan['cases']==prior['cases'] and len(plan['cases'])==64 and sum(len(c['turns']) for c in plan['cases'])==72
write(path,plan)
f=read('bench/results/mellum_studio_regression_freeze_v15_20261204.json')
f.update(at=plan['at'],scope='Current original Hermes73source freeze;historical Pi56retained only through explicit compatibility bridge.',plans_sha256={str(path):sha(path)},source_union_sha256={**f['source_union_sha256'],**plan['source_sha256']})
write(Path('bench/results')/freeze,f)
operator=Path('bench/results/mellum_hermes_normal_v73_operator_v1_20261204');operator.mkdir()
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py']:
    s=(Path('bench/results/mellum_hermes_normal_v62_operator_v1_20261204')/filename).read_text().replace('v62_original','v73_original').replace('v62_operator','v73_operator').replace('Hermes62','Hermes73').replace('mellum-v62-review','mellum-v73-review').replace('mellum_original_regression_freeze_v2_20261204.json',freeze)
    ast.parse(s);(operator/filename).write_text(s)
s=Path('bench/results/mellum_hermes_normal_v72_operator_v1_20261204/admit.py').read_text().replace('v72_studio','v73_original').replace('v72_operator','v73_operator').replace('mellum_studio_regression_freeze_v15_20261204.json',freeze).replace('exposed full Studio72','exposed original72turn/64case')
ast.parse(s);(operator/'admit.py').write_text(s)
print(json.dumps({'plan':str(path),'cases':64,'turns':72,'source_union':len(f['source_union_sha256']),'actual_model_calls':0}))
