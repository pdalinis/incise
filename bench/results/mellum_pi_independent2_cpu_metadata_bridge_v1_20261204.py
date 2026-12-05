from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
sys.path.insert(0,'bench');import yaml,incise_ops
from mellum_kb_contract_audit_v1 import value_at
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
oldpath=Path('bench/mellum_pi_kb_independent2_v4_20261204_plan.json');old=json.loads(oldpath.read_text());new=json.loads(oldpath.read_text())
new.update(name='mellum_pi_kb_independent2_v5_20261204',at=datetime.now(timezone.utc).isoformat(),results_dir='bench/results/mellum_pi_kb_independent2_v5_20261204',entry_verification='bench/results/mellum_host_regression_v2_20261204.json',cpu_preparation_bridge='bench/results/mellum_pi_independent2_cpu_metadata_bridge_v1_20261204.json')
newpath=Path('bench/mellum_pi_kb_independent2_v5_20261204_plan.json')
allowed={'name','at','results_dir','entry_verification','cpu_preparation_bridge'}
assert {k:v for k,v in new.items() if k not in allowed}=={k:v for k,v in old.items() if k not in allowed}
for p,h in old['source_sha256'].items():assert sha(root/p)==h,p
assert sha(old['binary'])==old['binary_sha256']
oldpool=Path(old['results_dir']);raw=oldpool/'cpu.jsonl';rows=list(map(json.loads,raw.read_text().splitlines()));cases={c['id']:c for c in json.loads(Path(old['cases']).read_text())['cases']}
assert len(rows)==72 and {(r['task_id'],r['seed']) for r in rows}=={(t,s) for s in old['seeds'] for t in old['tasks']}
scalars=[]
for r in rows:
 c=cases[r['task_id']];document=Path(c['fixture']).read_text();assert hashlib.sha256(document.encode()).hexdigest()==r['initial_sha256']
 for op in c['expected_operations']:
  document,error=incise_ops.apply_op(document,op['operation'],op['arguments']);assert error is None
 assert r['mechanical_pass'] and document==r['final_document'] and hashlib.sha256(document.encode()).hexdigest()==c['expected_sha256']==r['final_sha256']
 for op in c['expected_operations']:
  if op['operation']!='frontmatter-set-typed':continue
  actual=value_at(yaml.safe_load(document.split('---\n',2)[1]),op['arguments']['key']);wanted=op['arguments']['value'];assert type(actual) is type(wanted) and actual==wanted
  scalars.append({'task_id':r['task_id'],'seed':r['seed'],'key':op['arguments']['key'],'type':type(actual).__name__,'pass':True})
assert len(scalars)==14
with newpath.open('x') as f:json.dump(new,f,indent=2);f.write('\n')
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Metadata-only successor of model-unexposed Pi independent plan. Reuses original actual SDK ideal CPU dispatch without claiming new execution. All task/document/schema/runtime/SDK/controller/product/binary/decoding/caps/seeds fields and every source pin are identical; only plan name/time, fresh live destination, entry gate filename and this receipt reference change. Zero model calls.','candidate_gate':False,'old_plan':str(oldpath),'old_plan_sha256':sha(oldpath),'new_plan':str(newpath),'new_plan_sha256':sha(newpath),'allowed_metadata_changes':sorted(allowed),'unchanged_execution_fields':True,'source_pins_match':True,'cpu_raw':str(raw),'cpu_raw_sha256':sha(raw),'original_cpu_proof':str(oldpool/'cpu-proof.json'),'original_cpu_proof_sha256':sha(oldpool/'cpu-proof.json'),'whole_document_oracles_replayed':72,'pass':72,'scalar_checks':scalars}
with Path(new['cpu_preparation_bridge']).open('x') as f:json.dump(report,f,indent=2);f.write('\n')
# Freeze the complete union for BOTH independent model cohorts before either begins.
hpath=Path('bench/mellum_hermes_normal_independent2_v5_20261204_plan.json');h=json.loads(hpath.read_text());union={}
for plan in [new,h]:
 for p,expected in {**plan['source_sha256'],**plan.get('host_sha256',{}),**plan.get('fixture_sha256',{})}.items():
  assert sha(root/p)==expected,p
  assert p not in union or union[p]==expected,p
  union[p]=expected
assert new['runtime']==h['runtime'] and new['binary_sha256']==h['binary_sha256']
freeze={'at':datetime.now(timezone.utc).isoformat(),'scope':'Preregistered whole-source union for both independent Commons36 model cohorts; no model exposure yet. Developer-authored/inspected, not developer-blinded. CPU preparation does not qualify model quality.','plans':{'pi':str(newpath),'hermes':str(hpath)},'plan_sha256':{'pi':sha(newpath),'hermes':sha(hpath)},'source_union_sha256':dict(sorted(union.items())),'binary':new['binary'],'binary_sha256':new['binary_sha256'],'runtime':new['runtime'],'rule':'Verify every union file, both complete plan hashes, binary and runtime before each independent host and after both. No source tuning between hosts or seeds. Preserve any stopped/failed model cohort; do not call a tuned successor fresh independent content.','status':'Preregistered; wait for full joint regression entry gate and complete Hermes CPU audit before any independent model request.','candidate_gate':False}
with Path('bench/results/mellum_independent2_host_freeze_v2_20261204.json').open('x') as f:json.dump(freeze,f,indent=2);f.write('\n')
print(json.dumps({'pi_original_cpu_replayed':72,'typed_values':14,'execution_fields_unchanged':True,'both_host_union_files':len(union),'model_calls':0}))
