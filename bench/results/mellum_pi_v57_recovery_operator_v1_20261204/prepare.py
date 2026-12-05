"""Freeze current grounded Pi source and its 36-case direct-definition CPU plan."""
from pathlib import Path
import datetime,hashlib,json,subprocess
root=Path.cwd();out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2);stream.write('\n')
base=read('bench/mellum_pi_kb_independent7_v51_20261204_plan.json')
proofpath=Path('bench/results/mellum_named_recovery_root_v1_20261204/verification.json');proof=read(proofpath)
assert proof['pi_tests']==257 and proof['pi_typecheck'] and proof['benchmark_boundary_tests']==20
assert all(sha(p)==h for p,h in proof['source_sha256'].items())
scripted=Path('bench/results/mellum_named_recovery_root_v1_20261204/scripted-verification.json')
assert read(scripted)['sdk_sessions']==14 and read(scripted)['actual_model_calls']==0
sources=set(base['source_sha256'])|{str(p) for p in Path('plugins/pi/extension').glob('*.ts')}|{str(p) for p in Path('plugins/pi/test').glob('*.ts')}
sources|={str(p.relative_to(root)) for p in out.glob('*.py')}
sources|={'bench/mellum_kb_pi_v7.py',str(proofpath),str(scripted),
    'bench/results/mellum_named_recovery_protocol_v1_20261204/declaration.json',
    'bench/results/mellum_named_recovery_protocol_v1_20261204/root-application-declaration-v1.json'}
pins={p:sha(p) for p in sorted(sources)}
assert sha(base['binary'])==base['binary_sha256']
p=json.loads(json.dumps(base));p.update(name='mellum_pi_recovery57_cpu',seeds=[10],
    results_dir='bench/results/mellum_pi_kb_v57_recovery_20261204',entry_verification=None,
    action_tools=False,permitted_action_registry=True,source_sha256=pins,
    executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
    diagnostic_only=True,candidate_gate=False,
    scope='36 exposed kitchen tasks,seed10,current-source direct-definition ideal CPU dispatch only;not normal-provider model behavior,active-tool proof or qualification. Ordinary SDK activation separately tested in fourteen scripted HTTP sessions.',
    hypothesis='Withdrawing misunderstood injected JSON and retaining bounded named-family correction improves truthful semantic completion without supplying arguments.',
    benchmark_impact='Composition-wide model-facing private schemas/read results/refusals/framing changed. New named actual diagnostic and full model qualification required. Old pools historical.',
    stopping_rule='CPU collection preserves every row. No actual model requests in this full-plan pool. Separately frozen isolated diagnostic children use unchanged strict review.',
    decision_rule='Mechanical CPU36 and current-source fourteen ordinary scripted SDK checks required before exposed actual diagnostic; no release gate inferred.',
    case_order_declaration={'tasks_in_order':base['tasks'],'seeds':[10]})
assert p['sampling']==base['sampling'] and p['model_definition']==base['model_definition']
path=Path('bench/mellum_pi_kb_v57_recovery_20261204_plan.json');write(path,p)
write('bench/results/mellum_named_recovery_freeze_v1_20261204.json',{
    'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pre-exposure grounded-source freeze;not qualification.',
    'source_union_sha256':pins,'cpu_plan_sha256':sha(path),'binary_sha256':sha(base['binary']),
    'actual_grounded_model_calls':0,'candidate_gate':False})
print(json.dumps({'source_inputs':len(pins),'cpu_tasks':len(p['tasks']),'seeds':[10],'actual_model_calls':0}))
