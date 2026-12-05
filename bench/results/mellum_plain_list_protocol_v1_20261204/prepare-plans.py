from pathlib import Path
import json,hashlib,subprocess,datetime
root=Path.cwd();read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
focus=Path('bench/results/mellum_pi_v63_plain_list_operator_v1_20261204');diag=Path('bench/results/mellum_pi_v64_remaining_operator_v1_20261204')
for file in ['inspect-row.py','assess.py','admit.py','wait-inspect.py','closeout.py']:
 s=(Path('bench/results/mellum_pi_v59_owned_cells_operator_v1_20261204')/file).read_text().replace('mellum_pi_kb_v59_owned_cells_20261204','mellum_pi_kb_v63_plain_list_focus_20261204').replace('incise-final59-','incise-final63-').replace('mellum_final_pi_source_freeze_v2_20261204','mellum_plain_list_source_freeze_v1_20261204')
 s=s.replace("expected==10 and plan['seeds']==[10,11]","expected==12 and plan['seeds']==[12,13]").replace('len(rows)==10','len(rows)==12').replace('Focused ten actual entry','Focused twelve actual entry').replace('CPU10','CPU12').replace('Completed ten exposed','Completed twelve exposed').replace('All10 actual','All12 actual')
 (focus/file).write_text(s)
for file in ['inspect-row.py','assess.py','seal.py','run.py']:
 s=(Path('bench/results/mellum_pi_v57_recovery_operator_v1_20261204')/file).read_text().replace('mellum_pi_kb_diagnostic_v57_recovery_20261204','mellum_pi_kb_diagnostic_v64_remaining_20261204').replace('mellum_pi_kb_v57_recovery_20261204','mellum_pi_kb_v64_remaining_20261204').replace('incise-pi57-recovery-','incise-pi64-remaining-').replace('mellum_pi_recovery57_','mellum_pi_remaining64_')
 s=s.replace('mellum_named_recovery_freeze_v1_20261204','mellum_plain_list_source_freeze_v1_20261204').replace('mellum_named_recovery_root_v1_20261204','mellum_plain_list_sdk_v2_20261204')
 s=s.replace('source_union_sha256','source_union_sha256')
 s=s.replace("'cpu_n':36","'cpu_n':26").replace("'cpu_pass':36","'cpu_pass':26").replace('==36','==26').replace('==14','==32').replace('Full36','Remaining26').replace('all36','all26').replace('All36','All26').replace('CPU36','CPU26').replace("'n':36","'n':26").replace("'mechanical_pass':36","'mechanical_pass':26").replace("'planned_cases':36","'planned_cases':26").replace("'seed':10","'seed':12").replace('[(task,10)','[(task,12)').replace("'seeds':[10]","'seeds':[12]")
 s=s.replace("freeze['cpu_plan_sha256']","freeze['diagnostic_cpu_plan_sha256']")
 s=s.replace("q.update(name='mellum_pi_remaining64_'+task,tasks=[task],results_dir=str(child),executor_commit=commit,", "q.update(name='mellum_pi_remaining64_'+task,tasks=[task],results_dir=str(child),executor_commit=commit,entry_verification='bench/results/mellum_pi_kb_v63_plain_list_focus_20261204/verification.json',")
 s=s.replace('Full exposed kitchen seed10 diagnostic after named recovery and schema-only source grounding.','Remaining26 exposed independent8 tasks at seed12 under frozen plain-list repair source.').replace('Full exposed kitchen','Remaining exposed field-station').replace('named-family recovery without injected JSON','plain-list source repair remaining26').replace('full36','remaining26')
 (diag/file).write_text(s)
# Persisted merged JSON addresses existing immutable fixtures; no Markdown corpus rewrite.
merged=Path('bench/synthetic/mellum-kb-focused-v63-20261204');merged.mkdir()
oldcases=read('bench/synthetic/mellum-kb-independent7-v1-20261204/cases.json')['cases'];newcases=read('bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json')['cases']
with (merged/'cases.json').open('x') as f:json.dump({'scope':'Exposed focus only;unchanged original case objects and fixture paths. No independent or new corpus claim.','cases':oldcases+newcases},f,indent=2);f.write('\n')
proof=read('bench/results/mellum_plain_list_sdk_v2_20261204/verification.json');assert proof['pi_tests']==271 and proof['sdk_sessions']==32 and proof['typecheck'] and all(sha(p)==h for p,h in proof['source_sha256'].items())
inputs=set(read('bench/results/mellum_final_pi_source_freeze_v3_20261204.json')['source_sha256'])|set(proof['source_sha256'])|{str(merged/'cases.json')}
inputs|={str(p.relative_to(root)) for d in [focus,diag] for p in d.resolve().glob('*.py')}
inputs|={str(p) for p in Path('bench/results/mellum_plain_list_protocol_v1_20261204').glob('*.json')}
inputs|={'bench/results/mellum_plain_list_protocol_v1_20261204/prepare-plans.py','bench/results/mellum_plain_list_sdk_v2_20261204/verification.json','bench/results/mellum_plain_list_sdk_v2_20261204/scripted-verification.json','bench/results/mellum_plain_list_sdk_v2_20261204/scripted-sdk.py'}
pins={p:sha(p) for p in sorted(inputs)};base=read('bench/mellum_pi_kb_v59_owned_cells_20261204_plan.json');commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
base.update(source_sha256=pins,executor_commit=commit,entry_verification=None,seeds=[12,13],cases=str(merged/'cases.json'),tasks=['sequence-insert','meal-two-fields','meal-new','stages-insert','market-append','recipe-body'],name='mellum_pi_plain_list63_focus',results_dir='bench/results/mellum_pi_kb_v63_plain_list_focus_20261204',scope='Twelve exposed focus workflows,not full/independent qualification. Current plain-list source and matching B2;first ordered case previously failed at older source.',hypothesis='Actual source-style guards and complete owned numbered insertion prevent an unrequested checkbox and self-undo while preserving earlier literal completions.',case_order_declaration={'tasks_in_order':['sequence-insert','meal-two-fields','meal-new','stages-insert','market-append','recipe-body'],'seeds':[12,13]})
fp=Path('bench/mellum_pi_kb_v63_plain_list_focus_20261204_plan.json')
with fp.open('x') as f:json.dump(base,f,indent=2);f.write('\n')
d=dict(base);d.update(name='mellum_pi_remaining64_cpu',cases='bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json',tasks=[c['id'] for c in newcases[10:]],seeds=[12],results_dir='bench/results/mellum_pi_kb_v64_remaining_20261204',scope='Remaining26 exposed field-station tasks,ideal CPU dispatch only. Separately preregistered isolated actual diagnostic will retain every positive/negative outcome. Not qualification.',case_order_declaration={'tasks_in_order':[c['id'] for c in newcases[10:]],'seeds':[12]})
dp=Path('bench/mellum_pi_kb_v64_remaining_20261204_plan.json')
with dp.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
freeze={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'New plain-list source/host-specific pre-exposure freeze;not qualification. Same runtime and B2,old independent8 remains rejected.','source_sha256':pins,'focused_plan_sha256':sha(fp),'diagnostic_cpu_plan_sha256':sha(dp),'binary_sha256':base['binary_sha256'],'candidate_gate':False}
with Path('bench/results/mellum_plain_list_source_freeze_v1_20261204.json').open('x') as f:json.dump(freeze,f,indent=2);f.write('\n')
print({'source_inputs':len(pins),'focus':12,'diagnostic_cpu':26,'actual_model_calls':0})
