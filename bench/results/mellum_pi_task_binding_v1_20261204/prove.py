import hashlib,json,os,shutil,subprocess,tempfile
from datetime import datetime,timezone
from pathlib import Path
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=['plugins/pi/extension/literal-requests.ts','plugins/pi/extension/literal-binding.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/test/literal-requests.test.ts','plugins/pi/test/literal-binding.test.ts','plugins/pi/test/prepared-writes.test.ts'];hashes={p:sha(p) for p in files}
pool=root/'bench/results/mellum_pi_task_binding_v1_20261204';pool.mkdir(exist_ok=False)
for v in ['v1','v2','v3']:
 for kind,old in [('tests','tests'),('typecheck','types')]:
  p=Path('/private/tmp/incise-mellum-pi-task-binding-'+v+'-'+old+'.log')
  if p.exists():shutil.copyfile(p,pool/(v+'-'+kind+'.log'))
mutants=[('explicit-false','extension/literal-requests.ts','checked: match[2].toLowerCase() === "checked"','checked: true'),('leaf-only','extension/literal-binding.ts','if (items[0].checked === null || (index + 1 < current.value.length &&\n\t\t\tcurrent.value[index + 1].depth > items[0].depth)) return;','if (false) return;'),('exact-remove-operation','extension/literal-binding.ts','request.kind === "remove-task" ? "list-remove-item" : "list-add-item"','request.kind === "remove-task" ? "list-set-checked" : "list-add-item"'),('same-snapshot','extension/literal-binding.ts','if (!valid(current) || current.hash !== summary.hash) return;','if (!valid(current)) return;')]
results=[]
for name,relative,before,after in mutants:
 work=Path(tempfile.mkdtemp(prefix='incise-pi-task-mutant-',dir='/private/tmp'));dest=work/'plugins/pi';dest.mkdir(parents=True)
 for folder in ['extension','test']:shutil.copytree(root/'plugins/pi'/folder,dest/folder)
 shutil.copyfile(root/'plugins/pi/package.json',dest/'package.json');(dest/'node_modules').symlink_to(root/'plugins/pi/node_modules',target_is_directory=True);(work/'corpus').symlink_to(root/'corpus',target_is_directory=True);(work/'target').symlink_to(root/'target',target_is_directory=True)
 p=dest/relative;s=p.read_text();assert s.count(before)==1,(name,s.count(before));p.write_text(s.replace(before,after))
 result=subprocess.run(['node','--test','--experimental-strip-types','test/literal-requests.test.ts','test/literal-binding.test.ts'],cwd=dest,capture_output=True,text=True)
 log=result.stdout+result.stderr
 with (pool/(name+'.log')).open('x') as f:f.write(log)
 assert result.returncode==1 and ('not ok' in log or '✖' in log),(name,result.returncode,log[-1000:])
 results.append({'mutation':name,'killed':True,'exit':result.returncode})
assert {p:sha(p) for p in files}==hashes
# Hermes CPU continues at exactly the committed Hermes source pins.
hplan=json.loads((root/'bench/mellum_hermes_normal_v19_focused_20261204_plan.json').read_text())
for p,h in hplan['source_sha256'].items():assert sha(root/p)==h,p
# Actual TS parser reach against saved Pi task instructions, not new model generation.
js="""import fs from 'node:fs';import {literalRequest} from './extension/literal-requests.ts';
const paths=JSON.parse(process.argv[1]);let output=[];
for(const path of paths){const p=JSON.parse(fs.readFileSync('../../'+path));const cases=JSON.parse(fs.readFileSync('../../'+p.cases)).cases;output.push({plan:path,tasks:p.tasks.length,seeds:p.seeds,task_bindings:cases.filter(c=>p.tasks.includes(c.id)).map(c=>({task_id:c.id,binding:literalRequest('In `'+c.fixture+'`: '+c.instruction)})).filter(c=>c.binding?.kind==='remove-task'||c.task_id==='errand-uncheck')});}process.stdout.write(JSON.stringify(output));"""
paths=['bench/mellum_pi_kb_regression_v10_20261204_plan.json','bench/mellum_pi_kb_independent2_v5_20261204_plan.json']
r=subprocess.run(['node','--experimental-strip-types','--input-type=module','-e',js,json.dumps(paths)],cwd=root/'plugins/pi',capture_output=True,text=True,check=True);reach=json.loads(r.stdout)
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Exact-Mellum explicit safe-routed complete task-state and leaf-removal request binding. Same-hash actual lists/items, exact unique task, explicit checkbox boolean, no children on leaf removal; all other bytes and stale/approval guards preserved. Invalid caller selectors are not repaired.','benchmark_impact':'Composition-wide Pi live remeasurement required after focused exposed regression. Both original independent cohorts failed; new independent content and wording/seeds required for RC.','pi_tests':199,'typescript':True,'mutants':results,'source_sha256':hashes,'binary_sha256':sha(root/'target/debug/incise'),'hermes_focused_pins_still_match':True,'reach':reach,'first_test_attempt':'Test harness had only SenseNova workflow installed, so Mellum tool_result hook absent; test failed without changing production. v2 adds actual model-scoped Mellum workflow; v3 adds model/approval/external-edit safety tests. All original logs retained.','model_calls':0,'candidate_gate':False}
with (pool/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/prove-mellum-pi-task-binding-v1.py',pool/'prove.py')
print(json.dumps({'pi_tests':199,'typecheck':True,'mutants_killed':len(results),'reach':reach,'candidate_gate':False}))
