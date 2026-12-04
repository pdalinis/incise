from pathlib import Path
from datetime import datetime,timezone
import hashlib,importlib.util,json,shutil,subprocess,sys,types
from unittest.mock import patch
sys.path.insert(0,'bench')
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
spec=importlib.util.spec_from_file_location('hermes_tests',root/'plugins/hermes/test_plugin.py');tests=importlib.util.module_from_spec(spec);spec.loader.exec_module(tests)
from incise import mellum_literal_plan as current
from incise import safe_routed as host
oldsource=subprocess.check_output(['git','show','29533304:plugins/hermes/mellum_literal_plan.py'],text=True)
old=types.ModuleType('incise._old_literal_clarification_proof');old.__package__='incise';exec(compile(oldsource,'historical-literal.py','exec'),old.__dict__)
path=tests.scratch('bench/synthetic/mellum-kb-independent2-20261204/commons.md');before=Path(path).read_bytes()
prompt=f'In `{path}`: Rename History to "Timeline". Ask which section I mean if there are multiple matches; leave the file alone until clarified.'
with patch.object(host,'_run_read',wraps=host._run_read) as read:
 previous=old.clarification_observation(prompt,str(root));assert previous is None and not read.called
with patch.object(host,'_run_read',wraps=host._run_read) as read:
 observed=current.clarification_observation(prompt,str(root));assert observed and read.call_count==1
 assert read.call_args.args[0]=='outline' and Path(read.call_args.args[1]).resolve()==Path(path).resolve()
assert observed['candidates']==['Commons Notebook > Work > Kestrel > History','Commons Notebook > Archive > History']
assert observed['hash']==sha(path) and Path(path).read_bytes()==before
legacy_path=tests.scratch('bench/synthetic/mellum-kb-v4-20261204/atlas.md')
legacy=f'In `{legacy_path}`: Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess.'
assert old.clarification_observation(legacy,str(root))==current.clarification_observation(legacy,str(root))
controls={}
for name,p in [('extra-intent',prompt+' Also append "Extra" to Archive.'),('multiline',prompt+'\nRead the note.'),('unique',prompt.replace('History to','Archive to')),('absent',prompt.replace('History to','Absent to'))]:
 controls[name]=current.clarification_observation(p,str(root)) is None;assert controls[name]
# Reach on complete preregistered prompt populations, using their immutable initial documents read-only.
reach={}
for planpath in ['bench/mellum_hermes_normal_v18_full_20261204_plan.json','bench/mellum_hermes_normal_independent2_v8_20261204_plan.json','bench/mellum_hermes_normal_v21_focused_20261204_plan.json']:
 plan=json.loads(Path(planpath).read_text());cwd=str((root/plan['fixture_root']).resolve());records=[]
 for case in plan['cases']:
  for i,step in enumerate(case['turns'],1):
   a=old.clarification_observation(step['prompt'],cwd);b=current.clarification_observation(step['prompt'],cwd)
   if a!=b:records.append({'case_id':case['id'],'turn':i,'old_observation':bool(a),'new_observation':bool(b)})
 reach[planpath]={'changed_bindings':len(records),'records':records}
assert list(reach.values())[0]['changed_bindings']==0
assert list(reach.values())[1]['changed_bindings']==2 and list(reach.values())[2]['changed_bindings']==2
pool=Path('bench/results/mellum_hermes_nounfree_clarification_v1_20261204');pool.mkdir()
shutil.copyfile('/private/tmp/mellum-hermes-nounfree-clarification-tests.log',pool/'hermes-tests.log')
shutil.copyfile(__file__,pool/'prove.py')
r={'at':datetime.now(timezone.utc).isoformat(),'scope':'CPU counterfactual replay and real CLI outline proof on fixture copies; no model generation. Source fix follows stopped Hermes7/8 and completed Pi16/16 at previous frozen source.','benchmark_impact':'Composition-wide Hermes live remeasurement required after focused screen. Pi sources and all sourcepins unchanged; no default/core/other-model change.','previous_source_commit':'29533304','previous_literal_source_sha256':hashlib.sha256(oldsource.encode()).hexdigest(),'source_sha256':{p:sha(p) for p in ['plugins/hermes/mellum_literal_plan.py','plugins/hermes/test_plugin.py']},'binary_sha256':sha('target/debug/incise'),'previous_complete_request_observation':previous,'new_actual_outline_observation':observed,'actual_outline_reader_calls':1,'document_unchanged':True,'legacy_observation_byte_values_unchanged':True,'negative_controls':controls,'hermes_assertions_passed':847,'reach':reach,'model_calls':0,'candidate_gate':False}
(pool/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'hermes_assertions':847,'actual_outline_calls':1,'changed_bindings_by_population':{k:v['changed_bindings'] for k,v in reach.items()},'candidate_gate':False}))
