"""Preregister paired wrong-operation recovery before any outcomes."""
from pathlib import Path
import ast,datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent
def write(p,d):
    with Path(p).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
assert read(out/'verification.json')['new_exposed_request_bindings_per_host']==2
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
pi=read('bench/mellum_pi_kb_independent6_v48_20261204_plan.json');piname='mellum_pi_kb_v50_nested_state_20261204';pipath=Path('bench')/(piname+'_plan.json')
pi.update(name=piname,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),tasks=['routine-complete'],results_dir='bench/results/'+piname,entry_verification=None,executor_commit=commit,source_sha256={**{p:sha(p) for p in pi['source_sha256']},**{p:sha(p) for p in ['plugins/pi/extension/mellum-task-state.ts','plugins/pi/test/mellum-task-state.test.ts']}},
    hypothesis='After complete task-state binding verifies the actual unique item,parent relation and input hash,the argument-free structured operation changes only the existing nested checkbox with factual completion acrossseeds8/9.',
    benchmark_impact='Task-state targeted exposed recovery in both hosts. Shared framing/public tool descriptions/core unchanged. Pi128old workflow guard outputs identical across218actualcalls;new complete independent composition remains required.',
    scope='Exposed independent6 failed task-state request,seeds8/9,not fresh/full/RC.',
    decision_rule='Both actual seeds must preserve exact whole-file oracle,existing task identity/nesting and allotherbytes;structured mutation,actual final-hash check and factual full completion required. Refused wrong-family calls count in costs. No completed-case retries.',
    stopping_rule='Scripted2 and source/runtime admission before actual2. Review full reply,diff,hashes and checker eachcase;stop first wrong/missing edit,factual/policy/runtime/check/cap/wire failure. No source/decoding tuning between seeds or hosts.',
    prior_unused_protocol={'plan':'bench/mellum_pi_kb_independent6_v48_20261204_plan.json','reason':'Actually failedseventhcase with duplicatecheckedappend and false preserved-nesting claim. Guard-onlyPi49 then capped on malformed exact selectors with unchanged document. Both negative cohorts retained;not resumed or regraded.'},
    limitations=['Exposed failure recovery only. No fresh or full qualification.','Complete task-state and explicit parent clause parsed privately;real list/items must prove unique item,parent identity and same hash. Guard-only Pi49 failed and remains preserved.','Exact Mellum alias explicit safe-routed only.','New independent population required after this repair.'],
    case_order_declaration={'tasks_in_order':['routine-complete'],'seeds':[8,9]},
    source_epoch_declaration='Complete parent-state binding frozen after independent6 first exposure and guard-only failed recovery. Only failed request used for repair;other newcorpus requests not used to tune it.',scheduling='Pi actual first,then Hermes actual;one model host at a time. CPU/I/O may overlap;descriptive timings.')
write(pipath,pi)
h=read('bench/mellum_hermes_normal_independent6_v74_20261204_plan.json');hname='mellum_hermes_normal_v76_nested_state_20261204';hpath=Path('bench')/(hname+'_plan.json')
h.update(name=hname,at=pi['at'],cases=[c for c in h['cases'] if c['source_task_id']=='routine-complete'],results={s:'bench/results/'+hname+'_'+s for s in ['cpu','live']},source_sha256={p:sha(p) for p in h['source_sha256']},entry_verifications=[],ambiguity_targets=None,executor_commit=commit,
    hypothesis=pi['hypothesis'],benchmark_impact=pi['benchmark_impact'],scope=pi['scope'],decision_rule=pi['decision_rule'],stopping_rule=pi['stopping_rule'],limitations=pi['limitations'],control='Pi48 first fresh exposure fails with checked duplicate and false nesting claim. Same request globally exposed in Hermes;targeted recovery only.',prior_attempt=pi['prior_unused_protocol'],case_order_declaration=pi['case_order_declaration'],source_epoch_declaration=pi['source_epoch_declaration'])
assert len(h['cases'])==2;write(hpath,h)
union={**pi['source_sha256'],**h['source_sha256']}
assert all(sha(p)==v for p,v in union.items())
freeze=Path('bench/results/mellum_nested_state_focus_freeze_v1_20261204.json')
write(freeze,{'at':pi['at'],'scope':'Paired exposed wrong-operation recovery source freeze;not model accuracy or RC.','source_commit':commit,'plans_sha256':{str(pipath):sha(pipath),str(hpath):sha(hpath)},'source_union_sha256':union,'binary_sha256':sha(pi['binary'])})
pop=Path('bench/results/mellum_pi_v50_operator_v1_20261204');pop.mkdir()
for filename in ['assess.py','inspect-row.py','inspect-compact.py','wait-inspect.py','cpu-proof.py','closeout.py']:
    s=(Path('bench/results/mellum_pi_v47_operator_v1_20261204')/filename).read_text().replace('mellum_pi_kb_v47_entry_cell_20261204',piname).replace('mellum_pi_v47_operator','mellum_pi_v50_operator').replace('pi47','pi50').replace('mellum_entry_cell_focus_freeze_v1_20261204.json',freeze.name).replace('Pi47 entry-cell','Pi50 nested-state')
    ast.parse(s);(pop/filename).write_text(s)
s=(Path('bench/results/mellum_entry_cell_binding_v1_20261204/admit-pi.py')).read_text().replace('mellum_pi_kb_v47_entry_cell_20261204',piname).replace('mellum_entry_cell_focus_freeze_v1_20261204.json',freeze.name).replace('Pi47 failed-entry','Pi50 nested-state')
(pop/'admit.py').write_text(s)
hop=Path('bench/results/mellum_hermes_normal_v76_operator_v1_20261204');hop.mkdir()
for filename in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','admit.py']:
    s=(Path('bench/results/mellum_hermes_normal_v71_operator_v1_20261204')/filename).read_text().replace('v71_entry_cell','v76_nested_state').replace('v71_operator','v76_operator').replace('mellum-v71-review','mellum-v76-review').replace('Hermes71 entry-cell','Hermes76 nested-state').replace('mellum_entry_cell_binding_v1_20261204','mellum_nested_checkbox_state_v1_20261204')
    ast.parse(s);(hop/filename).write_text(s)
print(json.dumps({'pi':str(pipath),'hermes':str(hpath),'source_union':len(union),'actual_model_calls':0}))
