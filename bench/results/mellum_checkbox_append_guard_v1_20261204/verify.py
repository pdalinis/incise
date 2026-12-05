"""Reach analysis for the new wrong-operation guard before focused live tests."""
from pathlib import Path
import datetime,hashlib,json,re,subprocess
out=Path(__file__).resolve().parent;root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
requests=[]
for stem in ['mellum_pi_kb_regression_v40_studio_20261204','mellum_pi_kb_regression_v45_original_20261204']:
    p=read('bench/'+stem+'_plan.json');cases={c['id']:c for c in read(p['cases'])['cases']}
    for r in map(json.loads,(Path(p['results_dir'])/'raw.jsonl').read_text().splitlines()):
        c=cases[r['task_id']]
        requests.append({'id':stem+':'+r['task_id']+':s'+str(r['seed']),'prompt':f"In `{c['fixture']}`: {c['instruction']}",'calls':r['tool_calls']})
work=Path('/private/tmp/incise-mellum-checkbox-guard-reach-v1');assert not work.exists();work.mkdir()
requestpath=work/'requests.json';requestpath.write_text(json.dumps(requests))
r=subprocess.run(['node','--experimental-strip-types',str(out/'compare-guards.mjs'),'/private/tmp/incise-mellum-retained-pi-source-v1',str(root),str(requestpath)],capture_output=True,text=True)
(out/'guard-replay.stderr').write_text(r.stderr);assert r.returncode==0,r.stderr
replay=json.loads(r.stdout);assert replay['unchanged'] and replay['workflows']==128 and replay['intersections']==0
with (out/'guard-replay.json').open('x') as stream:json.dump(replay,stream,indent=2);stream.write('\n')
pi=(out/'pi-tests.log').read_text();count=sum(map(int,re.findall(r'ℹ tests (\d+)',pi)));assert count==240
assert 'ℹ fail 0' in pi and (out/'pi-typecheck.log').read_text().strip().endswith('tsc --noEmit')
h=(out/'hermes-tests-v2.log').read_text();assert h.strip().endswith('all checks passed.')
hc=h.count('  ok    ')
paths=['plugins/pi/extension/mellum-arguments.ts','plugins/pi/extension/mellum-workflow.ts','plugins/pi/test/mellum-arguments.test.ts','plugins/pi/test/mellum-workflow.test.ts','plugins/hermes/mellum_workflow.py','plugins/hermes/test_plugin.py']
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Bounded wrong-operation refusal and one corrective Pi family selection. No new task-name grammar,binding,public schema or core changes. No actual model outcome/RC claim.','baseline_commit':'f1de6165','benchmark_impact':'Targeted live task-state recovery in both hosts and new complete independent composition required. Old Pi128 calls cannot encounter new guard;explicit source bridge must separately refresh old audits/current hashes. Hermes broad/original/fresh remain required.','pi_tests':count,'pi_typecheck':True,'hermes_assertions':hc,'real_installed_hermes_file_guards':True,'first_hermes_test_attempt':'Test called nonexistent plugin.list_edit after successful guard assertions. Corrected only test to actual plugin._handle_edit;failed log preserved,v2fullsuite rerun.','old_actual_pi_workflows':128,'old_actual_pi_calls_replayed':replay['calls'],'old_guard_outputs_identical':True,'new_guard_intersections':0,'one_bounded_list_tool_selection_only':True,'automatic_edit_arguments_supplied':False,'source_sha256':{p:sha(p) for p in paths},'evidence_sha256':{p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='verification.json'},'candidate_gate':False,'remaining':'Preregistered exposed focused live recovery,then new independent population at frozen source;final source/version/package/docs/site/platformCI/publication.','producer_sha256':sha(__file__)}
with (out/'verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({k:report[k] for k in ['pi_tests','hermes_assertions','old_actual_pi_workflows','old_actual_pi_calls_replayed','new_guard_intersections','candidate_gate']}))
