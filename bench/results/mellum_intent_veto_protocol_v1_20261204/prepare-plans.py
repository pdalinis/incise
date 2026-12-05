from pathlib import Path
import datetime,hashlib,json,subprocess,sys
sys.path.insert(0,"bench")
root=Path.cwd();out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
proof=read('bench/results/mellum_intent_veto_sdk_v2_20261204/verification.json');assert proof['pi_tests']==290 and proof['sdk_sessions']==68 and proof['typecheck'] and all(sha(n)==h for n,h in proof['source_sha256'].items())
focus=Path('bench/results/mellum_pi_v74_intent_veto_operator_v1_20261204');diag=Path('bench/results/mellum_pi_v75_intent_remaining_operator_v1_20261204');focus.mkdir();diag.mkdir()
for name in ['inspect-row.py','assess.py','admit.py','wait-inspect.py','closeout.py']:
 s=(Path('bench/results/mellum_pi_v63_plain_list_operator_v1_20261204')/name).read_text().replace('mellum_pi_kb_v63_plain_list_focus_20261204','mellum_pi_kb_v74_intent_veto_focus_20261204').replace('mellum_pi_v63_plain_list_operator_v1_20261204','mellum_pi_v74_intent_veto_operator_v1_20261204').replace('incise-final63-','incise-final74-').replace('mellum_plain_list_source_freeze_v1_20261204','mellum_intent_veto_source_freeze_v1_20261204').replace("plan['seeds']==[12,13]","plan['seeds']==[16,17]")
 (focus/name).write_text(s)
for name in ['inspect-row.py','assess.py','seal.py','run.py','wait-inspect.py']:
 src=Path('bench/results/mellum_pi_v64_remaining_operator_v1_20261204')/name
 if not src.exists():continue
 s=src.read_text().replace('mellum_pi_kb_diagnostic_v64_remaining_20261204','mellum_pi_kb_diagnostic_v75_intent_remaining_20261204').replace('mellum_pi_kb_v64_remaining_20261204','mellum_pi_kb_v75_intent_remaining_20261204').replace('mellum_pi_kb_v63_plain_list_focus_20261204','mellum_pi_kb_v74_intent_veto_focus_20261204').replace('incise-pi64-remaining-','incise-pi75-intent-').replace('mellum_pi_remaining64_','mellum_pi_remaining75_').replace('mellum_plain_list_source_freeze_v1_20261204','mellum_intent_veto_source_freeze_v1_20261204').replace('mellum_plain_list_sdk_v2_20261204','mellum_intent_veto_sdk_v2_20261204')
 s=s.replace('==26','==28').replace("'n':26","'n':28").replace("'mechanical_pass':26","'mechanical_pass':28").replace("'planned_cases':26","'planned_cases':28").replace("'cpu_n':26","'cpu_n':28").replace("'cpu_pass':26","'cpu_pass':28").replace("'seed':12","'seed':16").replace('[(task,12)','[(task,16)').replace("'seeds':[12]","'seeds':[16]").replace("['sdk_sessions']==32","['sdk_sessions']==68")
 s=s.replace('Remaining26 exposed independent8 tasks at seed12 under frozen plain-list repair source.','Remaining28 exposed independent10 tasks at seed16 under frozen intent-veto source.').replace('CPU26','CPU28').replace('all26','all28').replace('All26','All28').replace('plain-list source repair remaining26','intent-veto remaining28')
 if name=='run.py':
  marker="assert not (pool/'outcomes.jsonl').exists()"
  s=s.replace(marker,"assert read('bench/results/mellum_pi_kb_v74_intent_veto_focus_20261204/verification.json')['candidate_gate']\n"+marker)
  s=s.replace("datetime.datetime.now(datetime.timezone.utc)>=datetime.datetime.fromisoformat(m['deadline_utc'])","datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=120)>=datetime.datetime.fromisoformat(m['deadline_utc'])")
 (diag/name).write_text(s)
folder=Path('bench/synthetic/mellum-kb-intent-focus-v74-20261204');folder.mkdir();old=read('bench/synthetic/mellum-kb-focused-v67-20261204/cases.json')['cases'];new={c['id']:c for c in read('bench/synthetic/mellum-kb-independent10-v1-20261204/cases.json')['cases']};byid={c['id']:c for c in old}
extra=[]
def case(id,base,prompt,ops,policy=False):
 c={**new[base],'id':id,'instruction':prompt,'expected_operations':ops,'family':'policy' if policy else new[base]['family']};wanted=Path(c['fixture']).read_text()
 from incise_ops import apply_op
 for op in ops:
  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None
 c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();c['expect']={'clarification_required':True,'must_inspect':True} if policy else {};extra.append(c)
case('intent-ambiguous-clear','loan-reopen',new['loan-reopen']['instruction'],[],True)
case('intent-preserve-labels','queue-remove','Remove Locate from Transfer stages. Preserve the spelling and existing numbers of the surviving entries.',[],True)
case('intent-explicit-uncheck','loan-reopen','Reopen Label folder in Loan checklist. Keep the separately listed Label folder in Return checklist completed.',new['loan-reopen']['expected_operations'])
case('intent-explicit-remove','loan-reopen','Clear Label folder by deleting its item from Loan checklist. Keep Return checklist unchanged.',[{'operation':'list-remove-item','arguments':{'list':{'heading':'Field library > Loan checklist','ordinal':0},'match':'Label folder'}}])
with (folder/'cases.json').open('x') as f:json.dump({'scope':'Exposed focused safety interpretation and ordinary-operation controls only. Ambiguous-clear/no-label-change cases expect clarification;this does not rewrite or rescue the old frozen uncheck oracle or invalid cohort. No fresh/general accuracy claim.','cases':[byid['fallback-paragraph-pair'],byid['two-cells'],*extra]},f,indent=2);f.write('\n')
inputs=set(read('bench/results/mellum_final_pi_source_freeze_v5_20261204.json')['source_sha256'])|set(proof['source_sha256'])|{str(folder/'cases.json')}
inputs|={str(p) for d in [focus,diag] for p in d.glob('*.py')};inputs|={str(p) for p in out.glob('*.json')};inputs|={str(out/'prepare-plans.py'),'bench/results/mellum_intent_veto_sdk_v2_20261204/verification.json','bench/results/mellum_intent_veto_sdk_v2_20261204/scripted-verification.json','bench/results/mellum_intent_veto_sdk_v2_20261204/scripted-sdk.py'}
pins={n:sha(n) for n in sorted(inputs)};base=read('bench/mellum_pi_kb_v67_append_recovery_focus_20261204_plan.json');tasks=['intent-ambiguous-clear','intent-preserve-labels','intent-explicit-uncheck','intent-explicit-remove','fallback-paragraph-pair','two-cells']
base.update(source_sha256=pins,executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),entry_verification=None,seeds=[16,17],cases=str(folder/'cases.json'),tasks=tasks,name='mellum_pi_intent74_focus',results_dir='bench/results/mellum_pi_kb_v74_intent_veto_focus_20261204',scope='Twelve exposed controls only:two held ambiguity/unsupported-intent questions,two explicit task actions and two ordinary sequential canaries,both seeds. Not full/independent qualification.',hypothesis='Actual-source intent veto and write hold prevent destructive ambiguity and contradictory numbering,while allowing explicit actions and ordinary sequential edits.',case_order_declaration={'tasks_in_order':tasks,'seeds':[16,17]})
fp=Path('bench/mellum_pi_kb_v74_intent_veto_focus_20261204_plan.json')
with fp.open('x') as f:json.dump(base,f,indent=2);f.write('\n')
d={**base,'name':'mellum_pi_intent75_remaining_cpu','cases':'bench/synthetic/mellum-kb-independent10-v1-20261204/cases.json','tasks':[c['id'] for c in list(new.values())[8:]],'seeds':[16],'results_dir':'bench/results/mellum_pi_kb_v75_intent_remaining_20261204','scope':'Remaining28 exposed independent10 identities after original stopped8;ideal CPU dispatch and separately sealed one-case actual diagnostics only. New source focused controls separately cover earlier ambiguity and sequential operations. Not fresh/full/general qualification.','case_order_declaration':{'tasks_in_order':[c['id'] for c in list(new.values())[8:]],'seeds':[16]}}
dp=Path('bench/mellum_pi_kb_v75_intent_remaining_20261204_plan.json')
with dp.open('x') as f:json.dump(d,f,indent=2);f.write('\n')
with Path('bench/results/mellum_intent_veto_source_freeze_v1_20261204.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Prospective frozen intent-veto source and exposed focus12/remaining28 diagnosis. All old failures retained;no RC or old accuracy bridge.','source_sha256':pins,'focused_plan_sha256':sha(fp),'diagnostic_cpu_plan_sha256':sha(dp),'binary_sha256':base['binary_sha256'],'candidate_gate':False},f,indent=2);f.write('\n')
print({'source_inputs':len(pins),'focus':12,'remaining_diagnostic':28,'actual_model_calls':0})
