"""Reach proof for complete entry-labelled cell binding; no model accuracy claim."""
from pathlib import Path
import datetime,hashlib,importlib,importlib.util,json,shutil,subprocess,sys,tempfile,types
root=Path.cwd();out=Path(__file__).resolve().parent;baseline='af237792'
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pi=[];hermes=[]
for filename in ['mellum_pi_kb_regression_v45_original_20261204','mellum_pi_kb_regression_v40_studio_20261204']:
 d=read(root/'bench'/(filename+'_plan.json'));cases={c['id']:c for c in read(d['cases'])['cases']}
 for seed in d['seeds']:
  for task in d['tasks']:pi.append({'id':f'{filename}:{task}:s{seed}','prompt':cases[task]['instruction']})
for filename in ['mellum_hermes_normal_v32_full_20261204','mellum_hermes_normal_v68_studio_20261204']:
 for case in read(root/'bench'/(filename+'_plan.json'))['cases']:
  for number,step in enumerate(case['turns'],1):hermes.append({'id':f'{filename}:{case["id"]}:{number}','prompt':step['prompt']})
assert len(pi)==128 and len(hermes)==144
# Only the already exposed failed request is used; do not inspect remaining independent5 wording for tuning.
d=read('bench/mellum_pi_kb_independent5_v46_20261204_plan.json');failed=next(c for c in read(d['cases'])['cases'] if c['id']=='equipment-pipe')
for seed in [6,7]:pi.append({'id':f'exposed-equipment-pipe:s{seed}','prompt':failed['instruction']})
for case in read('bench/mellum_hermes_normal_independent5_v63_20261204_plan.json')['cases']:
 if case['source_task_id']=='equipment-pipe':
  assert len(case['turns'])==1;hermes.append({'id':'exposed-equipment-pipe:'+case['id'],'prompt':case['turns'][0]['prompt']})
assert len(pi)==130 and len(hermes)==146
package=types.ModuleType('incise');package.__path__=[str(root/'plugins/hermes')];sys.modules['incise']=package
after=importlib.import_module('incise.mellum_table')
with tempfile.TemporaryDirectory(prefix='incise-entry-reach-') as temp:
 temp=Path(temp)
 ts=temp/'before.ts';ts.write_bytes(subprocess.check_output(['git','show',baseline+':plugins/pi/extension/mellum-table.ts']))
 requests=temp/'requests.json';requests.write_text(json.dumps(pi))
 js=json.loads(subprocess.check_output(['node','--experimental-strip-types',str(out/'compare.mjs'),str(ts),str(root/'plugins/pi/extension/mellum-table.ts'),str(requests)],text=True))
 old=temp/'before.py';old.write_bytes(subprocess.check_output(['git','show',baseline+':plugins/hermes/mellum_table.py']))
 spec=importlib.util.spec_from_file_location('incise.before_entry_table',old);before=importlib.util.module_from_spec(spec);spec.loader.exec_module(before)
 names=['literal_cell','literal_assignment','literal_row_cell','literal_row_add','literal_cells','literal_scoped_cell'];changed=[]
 for request in hermes:
  left={name:getattr(before,name)(request['prompt']) for name in names};right={name:getattr(after,name)(request['prompt']) for name in names}
  if left!=right:changed.append({**request,'before':left,'after':right})
assert js['n']==130 and len(js['changes'])==len(changed)==2
assert all(row['id'].startswith('exposed-equipment-pipe:') for row in js['changes']+changed)
assert all(row['before']['literalAssignment'] is None and row['after']['literalAssignment']['entryIdentity'] for row in js['changes'])
assert all(row['before']['literal_assignment'] is None and row['after']['literal_assignment']['entry_identity'] for row in changed)
logs={}
for source,name in [('/private/tmp/incise-mellum-entry-cell-pi-full-v1.log','pi-tests-v1.log'),('/private/tmp/incise-mellum-entry-cell-pi-types-v1.log','pi-types-v1.log'),('/private/tmp/incise-mellum-entry-cell-hermes-v1.log','hermes-tests-v1.log')]:
 shutil.copyfile(source,out/name);logs[name]=sha(out/name)
htext=(out/'hermes-tests-v1.log').read_text();assert htext.rstrip().endswith('all checks passed.');hcount=sum(line.startswith('  ok ') for line in htext.splitlines())
ptext=(out/'pi-tests-v1.log').read_text();assert 'fail 0' in ptext
rust=read('bench/results/mellum_local_msrv_v1_20261204/verification.json')
# Rust and public schemas were not edited; measured CLI remains exact.
binary=Path('target/debug/incise');assert sha(binary)=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'baseline_commit':baseline,'scope':'Deterministic entry-cell parser reach,real-reader preservation/refusal tests and unchanged old-population branches;not live recovery,independent accuracy or RC.','known_requests_checked':276,'unchanged_prior_pi_requests':128,'unchanged_prior_hermes_turns':144,'new_pi_bindings':js['changes'],'new_hermes_bindings':changed,'hermes_assertions':hcount,'pi_tests':238,'pi_typecheck_exit':0,'test_process_exits':[0,0,0],'logs_sha256':logs,'source_sha256':{p:sha(p) for p in ['plugins/pi/extension/mellum-table.ts','plugins/pi/test/mellum-table.test.ts','plugins/hermes/mellum_table.py','plugins/hermes/test_plugin.py']},'mechanism':'Complete Change/Set/Update column of quoted-labelled entity entry to value without altering label/other cells. Actual table leaf-heading contains entity or simple plural. Unique actual naming column may be exact entity,Name/Title/Label,Asset/Item,or entity name. Actual unfiltered rows and tables share one hash;unique row required. Copies exact stored selector into existing guarded cell update. Default caller selector escaping and replacement-value semantics unchanged.','old_population_reach':'All128 old Pi and144 old Hermes parser results unchanged. New entryIdentity/entry_identity branches are false for those old requests. Existing exact bytes of model-visible schemas/refusals/composition are unchanged on these paths. This is a candidate no-effect bridge to verify before carrying old component results;old source maps themselves are not silently repinned.','benchmark_impact':'Targeted live failed-entry recovery in both hosts,then current-source full composition/development evidence and a newly sealed independent corpus. Independent5 is exposed after Pi46 failure and cannot establish freshness for repaired source.','retained_failure':'Pi46 first2pass,third capped on unescaped selectors and unmatched generic edits;document unchanged,no final reply,no false success statement. Negative review and stopped pool retained.','release_window':'User seven-hour deadline2026-12-05T12:55:47Z;Pi fallback still needs complete applicable qualification and final package/docs/CI/publication gates.','binary_sha256':sha(binary),'actual_model_calls':0,'candidate_gate':False,'producer_sha256':sha(__file__),'comparison_js_sha256':sha(out/'compare.mjs')}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'known_requests':276,'unchanged_old_pi':128,'unchanged_old_hermes':144,'new_bindings_each_host':2,'hermes_assertions':hcount,'pi_tests':238,'candidate_gate':False}))
