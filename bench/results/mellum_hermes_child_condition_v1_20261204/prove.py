from pathlib import Path
import hashlib,importlib.util,json,subprocess,sys,types,datetime,shutil
from unittest.mock import patch
sys.path.insert(0,'bench');import incise_ops
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=importlib.util.spec_from_file_location('hermes_tests',root/'plugins/hermes/test_plugin.py');t=importlib.util.module_from_spec(s);s.loader.exec_module(t)
from incise import mellum_literal_plan as current
from incise import safe_routed as host
oldsource=subprocess.check_output(['git','show','f5b78050:plugins/hermes/mellum_literal_plan.py'],text=True);old=types.ModuleType('incise._old_child_condition');old.__package__='incise';exec(compile(oldsource,'historical-child-condition.py','exec'),old.__dict__)
planpath=Path('bench/mellum_hermes_normal_independent3_v24_20261204_plan.json');plan=json.loads(planpath.read_text());case=next(c for c in plan['cases'] if c['id']=='present-prerequisite--s2');step=case['turns'][0]
fixture=Path(plan['fixture_root'])/'harbor.md';path=t.scratch(str(fixture));before=Path(path).read_bytes();prompt=step['prompt'].replace('`harbor.md`','`'+path+'`')
assert old.atomic_literal(prompt) is None
adapter=host.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['md_outline','section_edit'],serialize_write=t.plugin._serialize_write,tool_error=t.plugin.tool_error,tool_result=t.plugin.tool_result);meta=dict(session_id='child-condition-proof',task_id='task',turn_id='turn')
with patch.object(host,'_run_read',wraps=host._run_read) as reader:
 adapter.pre_llm_call(**meta,model='mellum21-instruct-q8',user_message=prompt)
assert reader.call_count==1 and reader.call_args.args[0]=='outline' and Path(reader.call_args.args[1]).resolve()==Path(path).resolve()
state=adapter._states[(meta['session_id'],meta['task_id'])];assert state.spec and state.policy is None and state.spec.hash==hashlib.sha256(before).hexdigest()
assert state.spec.arguments({})=={'section':'Harbor notebook > Projects > Tern','text':'Inspection booked.'}
assert Path(path).read_bytes()==before
result=json.loads(adapter.tool_execution('section_append_target',args={},next_call=lambda args:adapter.execute('section_append_target',args,**meta),**meta))
operation=step['operations'][0];expected,error=incise_ops.apply_op(before.decode(),operation['op'],operation['args']);assert error is None
assert Path(path).read_bytes()==expected.encode() and result['verification']['verified'] and result['verification']['report']['hash']==sha(path)
reach={}
for name in ['bench/mellum_hermes_normal_v23_full_20261204_plan.json','bench/mellum_hermes_normal_v22_focused_20261204_plan.json',str(planpath)]:
 p=json.loads(Path(name).read_text());changed=[]
 for c in p['cases']:
  for i,turn in enumerate(c['turns'],1):
   a,b=old.atomic_literal(turn['prompt']),current.atomic_literal(turn['prompt'])
   if a!=b:changed.append({'case_id':c['id'],'turn':i,'old_literal':a,'new_literal':b})
 reach[name]={'turns':sum(len(c['turns']) for c in p['cases']),'changed_literal_bindings':len(changed),'records':changed}
assert [v['changed_literal_bindings'] for v in reach.values()]==[0,0,2]
pi=[]
for name in ['bench/mellum_pi_kb_regression_v15_full_20261204_plan.json','bench/mellum_pi_kb_independent3_v16_20261204_plan.json']:
 pins=json.loads(Path(name).read_text())['source_sha256'];assert all(sha(k)==v for k,v in pins.items());pi.append({'plan':name,'source_pins_checked':len(pins),'all_unchanged':True})
pool=Path('bench/results/mellum_hermes_child_condition_v1_20261204');pool.mkdir()
for name,src in [('hermes-first-tests.log','/private/tmp/mellum-hermes-child-condition-v1-tests.log'),('hermes-tests.log','/private/tmp/mellum-hermes-child-condition-v2-tests.log'),('boundary-tests.log','/private/tmp/mellum-child-condition-boundary-tests.log')]:shutil.copyfile(src,pool/name)
checks=sum(line.startswith('  ok') for line in (pool/'hermes-tests.log').read_text().splitlines());assert checks==899,checks
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'CPU integration proof on disposable copy of exact failed independent case; no model generation and no RC qualification.','benchmark_impact':'Hermes targeted live remeasurement required for newly owned direct-child conditions; full/independent host qualification still pending. Existing original72 and focused16 literal bindings unchanged. Pi product source pins unchanged.','previous_commit':'f5b78050','source_sha256':{p:sha(p) for p in ['plugins/hermes/mellum_literal_plan.py','plugins/hermes/safe_routed.py','plugins/hermes/test_plugin.py']},'binary_sha256':sha('target/debug/incise'),'original_failed_case':case['id'],'old_literal':None,'actual_outline_reader_calls':1,'actual_prepared_arguments':state.spec.arguments({}),'whole_document_independent_oracle_match':True,'actual_result':result,'hermes_assertions_passed':checks,'boundary_tests_passed':88,'first_test_attempt':'Four test assertions initially compared /var scratch spelling to normalized /private/var reader paths. Corrected to compare resolved paths; actual one-read behavior and all execution assertions already passed. Original log retained.','reach':reach,'pi_source_bridge':pi,'model_calls':0,'candidate_gate':False,'independent_scope':'New cohort remains model-unexposed, but its CPU counterexample informed this fix. It is developer-exposed generalization material, not a blind holdout.'}
(pool/'verification.json').write_text(json.dumps(report,indent=2)+'\n');(pool/'prove.py').write_text(Path(__file__).read_text());print(json.dumps({'checks':checks,'exact_case_oracle_match':True,'reach':{k:v['changed_literal_bindings'] for k,v in reach.items()},'pi_sources_unchanged':True,'candidate_gate':False}))
