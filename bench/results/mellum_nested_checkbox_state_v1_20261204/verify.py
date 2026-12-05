"""Verify narrow parent-state parser reach and actual guard/hash tests before model trials."""
from pathlib import Path
import datetime,hashlib,importlib,io,json,re,subprocess,sys,tarfile,types
out=Path(__file__).resolve().parent;root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
work=Path('/private/tmp/incise-mellum-nested-state-reach-v1');assert not work.exists();work.mkdir()
packet=subprocess.check_output(['git','archive','f1de6165','--','plugins/hermes'])
with tarfile.open(fileobj=io.BytesIO(packet)) as tar:tar.extractall(work,filter='data')
def load(package,path):
    module=types.ModuleType(package);module.__path__=[str(path)];sys.modules[package]=module
    return importlib.import_module(package+'.mellum_literal_plan')
before=load('prior_host',work/'plugins/hermes');after=load('current_host',root/'plugins/hermes')
receipts=[]
for stem in ['mellum_hermes_normal_v70_studio_20261204','mellum_hermes_normal_v62_original_20261204']:
    for case in read('bench/'+stem+'_plan.json')['cases']:
        for turn,step in enumerate(case['turns'],1):
            left=before.atomic_literal(step['prompt']);right=after.atomic_literal(step['prompt'])
            assert left==right and after.nested_checkbox_literal(step['prompt']) is None,(stem,case['id'],turn)
            receipts.append({'plan':stem,'case_id':case['id'],'turn':turn,'before':left,'after':right})
assert len(receipts)==144
focused=[]
for case in read('bench/mellum_hermes_normal_v75_checkbox_append_20261204_plan.json')['cases']:
    prompt=case['turns'][0]['prompt'];left=before.atomic_literal(prompt);right=after.atomic_literal(prompt)
    assert left is None and right['required_parent']=='Close reading room'
    focused.append({'case_id':case['id'],'before':left,'after':right})
with (out/'hermes-reach.json').open('x') as stream:json.dump({'old_turns':144,'unchanged':True,'receipts':receipts,'focused':focused},stream,indent=2);stream.write('\n')
r=subprocess.run(['node','--experimental-strip-types',str(out/'compare.mjs')],capture_output=True,text=True)
(out/'pi-reach.stderr').write_text(r.stderr);assert r.returncode==0,r.stderr
pi=json.loads(r.stdout)
with (out/'pi-reach.json').open('x') as stream:json.dump(pi,stream,indent=2);stream.write('\n')
# Recheck every actual old Pi tool argument against the earlier source guard.
priorwork=Path('/private/tmp/incise-mellum-checkbox-guard-reach-v1/requests.json')
r=subprocess.run(['node','--experimental-strip-types','bench/results/mellum_checkbox_append_guard_v1_20261204/compare-guards.mjs','/private/tmp/incise-mellum-retained-pi-source-v1',str(root),str(priorwork)],capture_output=True,text=True)
(out/'guard-replay.stderr').write_text(r.stderr);assert r.returncode==0,r.stderr
guards=json.loads(r.stdout);assert guards['intersections']==0 and guards['calls']==218
with (out/'guard-replay.json').open('x') as stream:json.dump(guards,stream,indent=2);stream.write('\n')
pilog=(out/'pi-tests.log').read_text();tests=sum(map(int,re.findall(r'ℹ tests (\d+)',pilog)));assert tests==243
hlog=(out/'hermes-tests-v2.log').read_text();assert hlog.strip().endswith('all checks passed.')
assert (out/'pi-typecheck.log').read_text().strip().endswith('tsc --noEmit')
paths=['plugins/pi/extension/mellum-task-state.ts','plugins/pi/extension/safe-routed.ts','plugins/pi/test/mellum-task-state.test.ts','plugins/hermes/mellum_literal_plan.py','plugins/hermes/test_plugin.py']
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Complete explicit-parent checkbox state binding through actual list/item readers. Private Mellum syntax only;no new public/core schema,selector fuzzy matching or task relocation. No model/RC claim.','baseline_commit':'123d2202','benchmark_impact':'Exposed task-state focused live recovery in both hosts and genuinely new complete independent composition. Old128Pi and144Hermes parser results unchanged;oldPi218guard calls unchanged. Hermes complete regressions remain required. Explicit version-matched Pi bridge required before retaining old components.','pi_tests':tests,'pi_typecheck':True,'hermes_assertions':hlog.count('  ok    '),'real_installed_hermes_guards':True,'old_pi_request_new_bindings':0,'old_hermes_turns_unchanged':144,'old_pi_actual_guard_calls_unchanged':218,'new_exposed_request_bindings_per_host':2,'actual_single_marker_exact_bytes':True,'actual_parent_relation_verified_at_input_hash':True,'wrong_parent_duplicate_item_duplicate_parent_mixed_hash_refused':True,'actual_stale_execution_refused':True,'first_hermes_test_attempt':'New stale probe missed a local subprocess import after all binding/exact-edit assertions passed. Added the test import only;fullv2rerun saved.','source_sha256':{p:sha(p) for p in paths},'evidence_sha256':{p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='verification.json'},'candidate_gate':False,'remaining':'Paired exposed focus,explicit retained Pi bridge,new independent7 qualification,current Hermes broad/original/new independent qualification or authorized preview afterdeadline,final packages/docs/source-version/CI/publication.','producer_sha256':sha(__file__)}
with (out/'verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({k:report[k] for k in ['pi_tests','hermes_assertions','old_hermes_turns_unchanged','old_pi_actual_guard_calls_unchanged','new_exposed_request_bindings_per_host','candidate_gate']}))
