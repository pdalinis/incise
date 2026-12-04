from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,sys,tempfile
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=['plugins/hermes/mellum_literal_plan.py','plugins/hermes/mellum_table.py','plugins/hermes/safe_routed.py','plugins/hermes/test_plugin.py','plugins/pi/extension/mellum-table.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/test/mellum-table.test.ts','plugins/pi/test/prepared-writes.test.ts'];hashes={p:sha(p) for p in files}
pool=root/'bench/results/mellum_complete_row_task_v1_20261204';pool.mkdir(exist_ok=False)
for source,name in [('/private/tmp/incise-mellum-complete-row-task-v1-hermes-tests.log','hermes-tests.log'),('/private/tmp/incise-mellum-complete-row-task-v1-pi-tests.log','pi-tests.log'),('/private/tmp/incise-mellum-complete-row-task-v1-pi-types.log','pi-typecheck.log')]:shutil.copyfile(source,pool/name)
hcount=sum(line.startswith('  ok ') for line in (pool/'hermes-tests.log').read_text().splitlines());assert hcount==829,hcount
assert 'ℹ tests 200' in (pool/'pi-tests.log').read_text() and 'ℹ tests 5' in (pool/'pi-tests.log').read_text()
mutants=[
 ('hermes','naming-column','mellum_table.py','if identity is not None and key != identity:','if False:'),
 ('hermes','uncertain-other-table','mellum_table.py','if any(matches_label(row[index]) for row in rows for index in possible):','if False:'),
 ('hermes','global-unique-row','mellum_table.py','if len(candidates) != 1:','if not candidates:'),
 ('hermes','source-selector','mellum_table.py',"'where': {columns[key]: row[key]}, 'column': columns[output], 'value': request['value']}","'where': {columns[key]: request['label']}, 'column': columns[output], 'value': request['value']}"),
 ('hermes','explicit-false','mellum_literal_plan.py',"'checked': match[2].lower() == 'checked'","'checked': True"),
 ('hermes','same-hash','mellum_table.py',"if not valid_hash(packet) or packet['hash'] != summary['hash']:",'if not valid_hash(packet):'),
 ('pi','naming-column','extension/mellum-table.ts','if (identity !== undefined && key !== identity) continue;','if (false) continue;'),
 ('pi','uncertain-other-table','extension/mellum-table.ts','if ((data.rows as string[][]).some(row => possibleNames.some(index => matchesLabel(row[index])))) return;','if (false) return;'),
 ('pi','global-unique-row','extension/mellum-table.ts','if (matches.length !== 1) return;','if (!matches.length) return;'),
 ('pi','source-selector','extension/mellum-table.ts','where: { [selected.columns[selected.key]]: selected.row[selected.key] },','where: { [selected.columns[selected.key]]: request.label },'),
 ('pi','same-hash','extension/mellum-table.ts','packet.hash !== summary.hash || ','')]
results=[]
for host,name,relative,before,after in mutants:
 work=Path(tempfile.mkdtemp(prefix='incise-complete-row-mutant-',dir='/private/tmp'));dest=work/'plugins'/host;dest.parent.mkdir(parents=True)
 if host=='hermes':
  shutil.copytree(root/'plugins/hermes',dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 else:
  dest.mkdir()
  for folder in ['extension','test']:shutil.copytree(root/'plugins/pi'/folder,dest/folder)
  shutil.copyfile(root/'plugins/pi/package.json',dest/'package.json');(dest/'node_modules').symlink_to(root/'plugins/pi/node_modules',target_is_directory=True)
 for directory in ['bench','corpus','target']:(work/directory).symlink_to(root/directory,target_is_directory=True)
 source=dest/relative;s=source.read_text();assert s.count(before)==1,(host,name,s.count(before));source.write_text(s.replace(before,after))
 env={**os.environ,'INCISE_BIN':str(root/'target/debug/incise'),'INCISE_TEST_NO_HERMES':'1'}
 if host=='hermes':
  code="import runpy,sys; m=runpy.run_path(sys.argv[1]); m['test_mellum_named_row_assignment'](); m['test_mellum_scoped_row_and_task_forms'](); sys.exit(bool(m['FAILURES']))"
  command=[sys.executable,'-c',code,str(dest/'test_plugin.py')]
 else:command=['node','--test','--experimental-strip-types','test/mellum-table.test.ts','test/prepared-writes.test.ts']
 result=subprocess.run(command,cwd=dest,env=env,capture_output=True,text=True);log=result.stdout+result.stderr
 with (pool/f'{host}-{name}.log').open('x') as f:f.write(log)
 assert result.returncode==1 and ('FAIL' in log if host=='hermes' else ('not ok' in log or '✖' in log)),(host,name,result.returncode,log[-1400:])
 assert 'SyntaxError' not in log,(host,name,'invalid mutant syntax')
 results.append({'host':host,'mutation':name,'killed':True,'exit':result.returncode})
assert {p:sha(p) for p in files}==hashes
# Reach uses recorded prompts only; no model generation or edited fixtures.
import runpy
os.environ['INCISE_TEST_NO_HERMES']='1';os.environ['INCISE_BIN']=str(root/'target/debug/incise');m=runpy.run_path(str(root/'plugins/hermes/test_plugin.py'))
from incise import mellum_table,mellum_literal_plan
reach=[]
for path in ['bench/mellum_hermes_normal_v18_full_20261204_plan.json','bench/mellum_hermes_normal_v19_focused_20261204_plan.json','bench/mellum_hermes_normal_independent2_v8_20261204_plan.json']:
 p=root/path;plan=json.loads(p.read_text());matched=[]
 for case in plan['cases']:
  for turn,step in enumerate(case['turns'],1):
   text=mellum_literal_plan.request_text(step['prompt']);kind=('scoped-row-cell' if mellum_table.literal_row_cell(step['prompt']) else 'complete-task' if text and mellum_literal_plan.task_literal(text) else 'named-assignment-safety' if mellum_table.literal_assignment(step['prompt']) else None)
   if kind:matched.append({'case_id':case['id'],'turn':turn,'surface':kind})
 reach.append({'plan':path,'plan_sha256':sha(p),'matching_turns':matched})
# Replay the saved naming counterexample as a new read-only inspection.
old=json.loads((root/'bench/results/mellum_named_identity_scope_counterexample_v1_20261204/verification.json').read_text());folder=Path(tempfile.mkdtemp(prefix='incise-named-identity-fixed-',dir='/private/tmp'));file=folder/'note.md';file.write_text(old['document']);prompt=f'In `{file}`: Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.'
assert mellum_table.prepare(prompt,str(folder)) is None
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Complete scoped row-cell replacement in both exact-Mellum safe-routed integrations; named assignments require unambiguous actual naming column and globally unique matching row. Ambiguous/unknown naming fields in another matching table cannot be ignored. Hermes gains already-tested complete task-state/leaf-removal forms, with existing semantic binding/leaf/read/write/hash/check guards. No core, default schema, other-model or invalid caller-selector changes.','benchmark_impact':'Composition-wide live remeasurement required in both hosts after focused exposed regression. Original independent and focused failures remain retained. No RC qualification from deterministic tests.','hermes_assertions':hcount,'pi_tests':205,'pi_typecheck':True,'mutations':results,'source_sha256':hashes,'binary_sha256':sha(root/'target/debug/incise'),'production_source_unchanged_by_mutants':True,'naming_counterexample_now_declines':True,'reach':reach,'model_calls':0,'candidate_gate':False}
with (pool/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/prove-mellum-complete-row-task-v1.py',pool/'prove.py')
print(json.dumps({'hermes_assertions':hcount,'pi_tests':205,'mutants_killed':len(results),'counterexample_declined':True,'reach':[(r['plan'],len(r['matching_turns'])) for r in reach],'candidate_gate':False}))
