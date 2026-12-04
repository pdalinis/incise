from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,sys,urllib.request
sys.path.insert(0,'bench');from incise_ops import apply_op
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/mellum_pi_kb_independent3_v16_20261204_plan.json');plan=json.loads(p.read_text());pool=Path(plan['results_dir']);rows=list(map(json.loads,(pool/'cpu.jsonl').read_text().splitlines()));assert len(rows)==72
assert [(r['task_id'],r['seed']) for r in rows]==[(t,s) for s in plan['seeds'] for t in plan['tasks']]
cases={c['id']:c for c in json.loads(Path(plan['cases']).read_text())['cases']};checks=[];unchanged=0
for r in rows:
 c=cases[r['task_id']];before=Path(c['fixture']).read_text();wanted=before
 for op in c['expected_operations']:
  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None,(r['task_id'],error)
 assert r['mechanical_pass'] and wanted==r['final_document'] and hashlib.sha256(wanted.encode()).hexdigest()==c['expected_sha256']==r['final_sha256']
 assert hashlib.sha256(before.encode()).hexdigest()==r['initial_sha256']
 if before==wanted:unchanged+=1;continue
 trace=list(map(json.loads,Path(r['cli_trace']).read_text().splitlines()))
 assert any(t.get('exit')==0 and t.get('check',{}).get('schema_version')==1 and t['check'].get('hash')==r['final_sha256'] and len(t.get('argv',[]))>1 and t['check'].get('path')==t['argv'][1] for t in trace)
 checks.append({'task_id':r['task_id'],'seed':r['seed'],'hash':r['final_sha256']})
assert len(checks)==62 and unchanged==10
freeze=json.loads(Path('bench/results/mellum_independent3_host_freeze_v1_20261204.json').read_text())
for n,h in freeze['source_union_sha256'].items():assert sha(n)==h,n
for host,n in freeze['plans'].items():assert sha(n)==freeze['plan_sha256'][host],n
assert sha(plan['binary'])==plan['binary_sha256']
assert json.load(urllib.request.urlopen('http://127.0.0.1:8081/props'))==plan['runtime']
terminal=json.loads((pool/'cpu-review-terminal.json').read_text());assert terminal['mode']=='cpu' and terminal['stopped'] is None and terminal['reviewed_cases']==[]
shutil.copyfile('/private/tmp/incise-mellum-pi-independent3-v16-cpu.log',pool/'cpu-controller.log');shutil.copyfile(__file__,pool/'cpu-proof.py')
r={'at':datetime.now(timezone.utc).isoformat(),'scope':'New independent3 original72 ideal execution through actual Pi SDK and unchanged v5 executor, wrapped by v6 parent observer. Independent whole-document Python oracle and actual final-hash checks for62 changed cases. Ten zero-operation/read-only cases establish fixture preservation only, not model policy/answer accuracy. No model calls or model exposure; CPU does not establish independent model generalization.','controller_exit':0,'n':72,'pass':72,'complete':True,'model_calls':0,'actual_final_hash_checks':checks,'zero_operation_fixture_preservation':10,'source_union_files_verified':len(freeze['source_union_sha256']),'both_frozen_plans_verified':True,'binary_verified':True,'runtime_verified':True,'plan_sha256':sha(p),'raw_sha256':sha(pool/'cpu.jsonl'),'model_exposed':False,'candidate_gate':False}
with (pool/'cpu-proof.json').open('x') as out:json.dump(r,out,indent=2);out.write('\n')
print(json.dumps({'n':72,'pass':72,'actual_final_hash_checks':62,'frozen_sources':len(freeze['source_union_sha256']),'model_exposed':False,'candidate_gate':False}))
