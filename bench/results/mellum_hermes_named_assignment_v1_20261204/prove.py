import hashlib,json,os,shutil,subprocess,sys,tempfile
from datetime import datetime,timezone
from pathlib import Path
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=root/'plugins/hermes/mellum_table.py';original=source.read_text();source_hash=sha(source)
pool=root/'bench/results/mellum_hermes_named_assignment_v1_20261204';pool.mkdir(exist_ok=False)
for src,name in [('/private/tmp/incise-mellum-named-assignment-v1-tests.log','plugin-tests.log'),('/private/tmp/incise-mellum-named-assignment-v1-boundaries.log','mellum-boundaries.log')]:shutil.copyfile(src,pool/name)
mutants=[('global-row-uniqueness',"if len(candidates) != 1:","if not candidates:"),('same-snapshot',"if not valid_hash(packet) or packet['hash'] != summary['hash']:","if not valid_hash(packet):"),('stored-selector',"'where': {columns[key]: row[key]}, 'column': columns[output]","'where': {columns[key]: row[key].replace('\\\\|', '|')}, 'column': columns[output]"),('preserved-identity',"if request.get('preserve_label') and key in outputs and row[key] != request['value']:","if False:")]
results=[]
for name,before,after in mutants:
 assert original.count(before)==1,(name,original.count(before))
 work=Path(tempfile.mkdtemp(prefix='incise-named-assignment-mutant-',dir='/private/tmp'));dest=work/'plugins/hermes';shutil.copytree(root/'plugins/hermes',dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 (dest/'mellum_table.py').write_text(original.replace(before,after))
 env={**os.environ,'INCISE_BIN':str(root/'target/debug/incise'),'INCISE_TEST_NO_HERMES':'1'}
 code="import runpy,sys; m=runpy.run_path(sys.argv[1]); m['test_mellum_named_row_assignment'](); sys.exit(bool(m['FAILURES']))"
 result=subprocess.run([sys.executable,'-c',code,str(dest/'test_plugin.py')],capture_output=True,text=True,env=env)
 log=result.stdout+result.stderr
 with (pool/(name+'.log')).open('x') as f:f.write(log)
 assert result.returncode==1 and 'FAIL' in log,(name,result.returncode,log[-1200:])
 results.append({'mutation':name,'killed':True,'exit':result.returncode,'failed_assertions':[s.strip() for s in log.splitlines() if 'FAIL' in s]})
assert sha(source)==source_hash
# Parser reach is measured on saved prompts; no model calls or edited fixtures.
import importlib.util
spec=importlib.util.spec_from_file_location('incise',root/'plugins/hermes/__init__.py',submodule_search_locations=[str(root/'plugins/hermes')]);module=importlib.util.module_from_spec(spec);sys.modules['incise']=module;spec.loader.exec_module(module)
from incise import mellum_table
reach=[]
for path in ['bench/mellum_hermes_normal_v18_full_20261204_plan.json','bench/mellum_hermes_normal_independent2_v8_20261204_plan.json']:
 p=root/path;plan=json.loads(p.read_text());changed=[];turns=0
 for c in plan['cases']:
  for i,t in enumerate(c['turns'],1):
   turns+=1;parsed=mellum_table.literal_assignment(t['prompt'])
   if parsed:changed.append({'case_id':c['id'],'turn':i,'new_assignment':parsed})
 reach.append({'plan':path,'plan_sha256':sha(p),'turns':turns,'new_bindings':changed})
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Exact-Mellum safe-routed complete named-row assignment; inspect all tables with requested output column, require globally unique row label and same-hash unfiltered readers, then copy actual stored selector. Preserve explicit identity constraint. No invalid caller selector repair.','benchmark_impact':'Composition-wide live remeasurement required for Hermes after focused exposed regression. Existing development72/72 remains historical at prior source; both independent hosts failed and cannot qualify RC. New independent content/wording remains required after remediation.','plugin_assertions':789,'mellum_boundary_tests':36,'mutations':results,'production_source_unchanged_by_mutation_testing':True,'source_sha256':{str(p.relative_to(root)):sha(p) for p in [source,root/'plugins/hermes/safe_routed.py',root/'plugins/hermes/test_plugin.py']},'binary_sha256':sha(root/'target/debug/incise'),'reach':reach,'model_calls':0,'candidate_gate':False}
with (pool/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'plugin_assertions':789,'boundaries':36,'mutants_killed':len(results),'reach':[(r['plan'],len(r['new_bindings'])) for r in reach],'candidate_gate':False}))
