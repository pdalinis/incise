"""Measure named-row binding/refusal reach and retain exact unchanged Pi evidence."""
from pathlib import Path
import datetime,hashlib,importlib,importlib.util,json,shutil,subprocess,sys,tempfile,types
root=Path.cwd();out=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text())
package=types.ModuleType('incise');package.__path__=[str(root/'plugins/hermes')];sys.modules['incise']=package
current=importlib.import_module('incise.mellum_table');workflow=importlib.import_module('incise.mellum_workflow')
baseline='174475a6';requests=[]
for name in ['mellum_hermes_normal_v32_full_20261204','mellum_hermes_normal_independent4_v35_20261204']:
 for case in read(root/'bench'/(name+'_plan.json'))['cases']:
  for number,step in enumerate(case['turns'],1):requests.append({'id':f'{name}:{case["id"]}:{number}','prompt':step['prompt']})
assert len(requests)==144
with tempfile.TemporaryDirectory(prefix='incise-named-row-reach-') as temp:
 modules=[]
 for name in ['mellum_table','mellum_workflow']:
  path=Path(temp)/(name+'.py');path.write_bytes(subprocess.check_output(['git','show',baseline+':plugins/hermes/'+name+'.py']))
  spec=importlib.util.spec_from_file_location('incise.before_'+name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
 before,before_workflow=modules;changed=[];guards=[]
 for request in requests:
  left,right=before.literal_row_add(request['prompt']),current.literal_row_add(request['prompt'])
  if left!=right:changed.append({**request,'before':left,'after':right})
  args={'path':'studio.md','action':'append','text':'| a | b |'}
  left,right=before_workflow.argument_remedy(request['prompt'],'section_edit',args),workflow.argument_remedy(request['prompt'],'section_edit',args)
  if left!=right:guards.append({**request,'before':left,'after':right})
assert len(changed)==2 and all(':material-add--s' in x['id'] and x['before'] is None and x['after']['named_cells'] for x in changed)
assert len(guards)==2 and all(x['before'] is None and 'table_edit' in x['after'] for x in guards)
pi_path=Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json');pi=read(pi_path)
assert len(pi['source_sha256'])==138 and all(sha(p)==h for p,h in pi['source_sha256'].items()) and sha(pi['binary'])==pi['binary_sha256']
sys.path.insert(0,'bench');import mellum_kb_audit_v5
pool=Path(pi['results_dir']);retained=mellum_kb_audit_v5.audit(pi_path.resolve(),pool/'manual-reply-reviews.json')
assert retained['candidate_gate'] and retained['regraded_trials']==retained['pass']==72
logpath=Path('/private/tmp/incise-mellum-named-row-tests-v3.log');log=logpath.read_text();assert log.rstrip().endswith('all checks passed.')
count=sum(line.startswith('  ok ') for line in log.splitlines())
for source,target in [(logpath,'hermes-tests-v3.log'),(Path('/private/tmp/incise-mellum-named-row-tests-v1.log'),'hermes-tests-v1-failed.log')]:shutil.copyfile(source,out/target)
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Deterministic named-row binding and wrong-family guard;not live recovery or RC.','prior_deterministic_snapshot':'bench/results/mellum_named_row_addition_v1_20261204/verification.json;1329passing assertions before adding explicit positional-row section-guard test. Product code unchanged;historical snapshot retained.', 'baseline_commit':baseline,'requests_checked':144,'changed':changed,'section_guard_changed':guards,'unchanged_bindings':142,'unchanged_guard_results':142,'hermes_assertions':count,'hermes_process_exit':0,'benchmark_impact':'Targeted row-addition live remeasurement followed by full Hermes composition regression.2new labelled-row bindings and2section-family refusals across144existing turns. Pi138 inputs and B1 unchanged;retain Pi40 under exact no-effect bridge only.','mechanism':'Complete Append/Add a named-table row with comma-separated labelled cells. Actual unique table columns determine every value and its order;require exact full coverage with no duplicate,unknown,missing or ambiguous prefix labels. Existing hash-guarded table-add-row inserts within table. Recognized positional and labelled row-addition requests refuse section_edit even when preparation declines.','retained_failure':'Hermes68 passed12reviewed cases then section-appended an orphan Cotton tape pipe line outside Materials. Actual final table/row readers confirm only3original rows. Incorrect changed document and false completion remain failed.','reach_expectation_correction':'Initial verifier expected4guard changes by assuming the earlier positional-row fixture was in this144turn population. Actual comparison finds2,only material-add seeds4/5. No model outcomes were involved. Positional-row guard is exercised by deterministic tests.', 'test_iteration':'First suite caught a label with no value accepted by lexical recognition;added requirement for label and value tokens. Actual column binding already refused that missing value. Failed log retained.','source_sha256':{p:sha(p) for p in ['plugins/hermes/mellum_table.py','plugins/hermes/mellum_workflow.py','plugins/hermes/test_plugin.py']},'pi_bridge':{'source_inputs_verified':138,'source_sha256':pi['source_sha256'],'reviewed_passes_retained':72,'raw_workflow_passes':70,'declared_adjudications':2,'raw_sha256':sha(pool/'raw.jsonl'),'closeout_sha256':sha(pool/'closeout.json')},'binary_sha256':sha(pi['binary']),'prior_claims':'Hermes68 remains failed. Prior protocols and Hermes archive16 predate this repair;new named protocols and package proof required. Independent5 remains model-unexposed and was not consulted for tuning. Original and independent qualification still pending.','producer_sha256':sha(__file__),'actual_model_calls':0,'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'hermes_assertions':count,'new_bindings':2,'new_section_refusals':2,'unchanged_pi_pins':138,'candidate_gate':False}))
