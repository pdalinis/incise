"""Preregister exposed failed-entry recovery in both hosts before new model outcomes."""
from pathlib import Path
import datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent
write=lambda p,d:Path(p).open('x').write(json.dumps(d,indent=2)+'\n')
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
pi=read('bench/mellum_pi_kb_independent5_v46_20261204_plan.json');pi_name='mellum_pi_kb_v47_entry_cell_20261204'
pi.update(name=pi_name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),tasks=['equipment-pipe'],results_dir='bench/results/'+pi_name,entry_verification=None,executor_commit=commit,
 source_sha256={p:sha(p) for p in pi['source_sha256']},
 hypothesis='Complete entry-labelled single-cell request resolves actual Equipment table,naming column and escaped stored selector,then changes only Custodian with factual completion across seeds6/7.',
 benchmark_impact='Targeted exposed failed-entry recovery in both hosts;new complete entry grammar and guarded binding. Known old128Pi and144Hermes requests unchanged in deterministic comparison;new2bindings perhost for exposed failed request. No public/core selector change.',
 scope='Exposed independent5 failed-entry Pi recovery2,seeds6/7;not fresh,complete composition or RC.',
 decision_rule='Both actual cases require exact whole-document oracle,only requested Custodian change,retained literal label/other cells,actual structured guarded mutation,final-hash check,factual full-reply review and typed/structured contract pass. No completed-case retry.',
 stopping_rule='Scripted2 and runtime/source admission must pass and be committed before actual calls. Full displayed reply/document/check review after every case. Stop first wrong/missing edit,false or missing completion,policy/host/wire/cap/check failure. No source/decoding tuning within/between hosts/seeds.',
 prior_unused_protocol={'plan':'bench/mellum_pi_kb_independent5_v46_20261204_plan.json','reason':'Actually failed on thirdcase;preserved as failed,not resumed or regraded. This is an exposed repair retest,not independent qualification.'},
 scheduling='Pi focus actual first,then Hermes focus actual;one actual model host at a time. CPU/I/O may overlap;timings descriptive.',
 source_epoch_declaration='Entry-cell extension frozen after independent5 first exposure and preserved failure. New independent corpus needed after repair;do not claim independent5 fresh.')
pi['limitations'].append('The independent5 corpus is now exposed. This focused recovery cannot refresh independent accuracy;new sealed content and wording required.')
pipath=Path('bench')/(pi_name+'_plan.json');write(pipath,pi)
h=read('bench/mellum_hermes_normal_independent5_v63_20261204_plan.json');control=read('bench/mellum_hermes_normal_v69_named_row_20261204_plan.json');h_name='mellum_hermes_normal_v71_entry_cell_20261204'
h.update(name=h_name,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),cases=[c for c in h['cases'] if c['source_task_id']=='equipment-pipe'],
 source_sha256={p:sha(p) for p in h['source_sha256']},results={s:'bench/results/'+h_name+'_'+s for s in ['cpu','live']},entry_verifications=[],auditor=control['auditor'],grading_revision=control['grading_revision'],ambiguity_targets=None,
 hypothesis=pi['hypothesis'],benchmark_impact=pi['benchmark_impact'],scope='Exposed independent5 failed-entry Hermes recovery2,seeds6/7;Pi failure known,not fresh or full qualification.',executor_commit=commit,
 control='Pi46 fails third independent5 case with unescaped source selectors,unchanged document,turn cap and no final reply. Hermes variant was preauthored but never run against actual model;now globally exposed request.',
 prior_attempt={'plan':'bench/mellum_pi_kb_independent5_v46_20261204_plan.json','reason':'Known Pi failure;paired host recovery under new source,not a retry of completed Hermes outcomes.'},
 stopping_rule=pi['stopping_rule'],decision_rule=pi['decision_rule'],limitations=pi['limitations'])
assert len(h['cases'])==2 and [c['seed'] for c in h['cases']]==[6,7]
hpath=Path('bench')/(h_name+'_plan.json');write(hpath,h)
union={}
for d in [pi,h]:
 for p,v in d['source_sha256'].items():assert p not in union or union[p]==v;union[p]=v
for d in [pi,h]:
 for field in ['source_sha256','fixture_sha256','host_sha256']:
  assert all(sha(p)==v for p,v in d.get(field,{}).items()),field
freeze=Path('bench/results/mellum_entry_cell_focus_freeze_v1_20261204.json');write(freeze,{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Cross-host exposed entry-cell recovery source freeze;not independent or release qualification.','source_commit':commit,'plans_sha256':{str(pipath):sha(pipath),str(hpath):sha(hpath)},'source_union_sha256':union,'binary_sha256':sha(pi['binary'])})
pop=Path('bench/results/mellum_pi_v47_operator_v1_20261204');pop.mkdir();prior=Path('bench/results/mellum_pi_v46_operator_v1_20261204')
for name in ['assess.py','inspect-row.py','inspect-compact.py','wait-inspect.py']:
 s=(prior/name).read_text().replace('mellum_pi_kb_independent5_v46_20261204',pi_name).replace('mellum_pi_v46_operator','mellum_pi_v47_operator').replace('pi46','pi47');(pop/name).write_text(s)
s=(prior/'cpu-proof.py').read_text().replace('mellum_pi_kb_independent5_v46_20261204',pi_name).replace('mellum_pi_fallback_freeze_v1_20261204.json',freeze.name).replace('==72','==2').replace("'n':72","'n':2").replace("'mechanical_pass':72","'mechanical_pass':2").replace('72 ideal','2 ideal');(pop/'cpu-proof.py').write_text(s)
s=Path('bench/results/mellum_pi_v39_operator_v1_20261204/closeout.py').read_text().replace('mellum_pi_kb_v39_typed_preservation_20261204',pi_name).replace('mellum_typed_preservation_focus_freeze_v2_20261204.json',freeze.name).replace('Pi39 typed-preservation','Pi47 entry-cell');(pop/'closeout.py').write_text(s)
hop=Path('bench/results/mellum_hermes_normal_v71_operator_v1_20261204');hop.mkdir();prior=Path('bench/results/mellum_hermes_normal_v69_operator_v1_20261204')
for name in ['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','admit.py']:
 s=(prior/name).read_text().replace('v69_named_row','v71_entry_cell').replace('v69_operator','v71_operator').replace('mellum-v69-review','mellum-v71-review').replace('Hermes69 named-row-addition','Hermes71 entry-cell').replace('mellum_named_row_addition_v2_20261204','mellum_entry_cell_binding_v1_20261204')
 (hop/name).write_text(s)
print(json.dumps({'pi':str(pipath),'hermes':str(hpath),'frozen_union':len(union),'scope':'Exposed focus4 total;independent accuracy not established.'}))
