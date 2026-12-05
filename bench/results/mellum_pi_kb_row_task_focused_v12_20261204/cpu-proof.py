from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,sys
sys.path.insert(0,'bench');from incise_ops import apply_op
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/mellum_pi_kb_row_task_focused_v12_20261204_plan.json');plan=json.loads(p.read_text());pool=Path(plan['results_dir']);rows=list(map(json.loads,(pool/'cpu.jsonl').read_text().splitlines()));cases={c['id']:c for c in json.loads(Path(plan['cases']).read_text())['cases']}
assert len(rows)==16 and len({(r['task_id'],r['seed']) for r in rows})==16
assert {(r['task_id'],r['seed']) for r in rows}=={(t,s) for t in plan['tasks'] for s in plan['seeds']}
checks=[]
for r in rows:
 c=cases[r['task_id']];initial=Path(c['fixture']).read_text();wanted=initial
 for op in c['expected_operations']:
  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None
 assert r['mechanical_pass'] and wanted==r['final_document'] and hashlib.sha256(wanted.encode()).hexdigest()==c['expected_sha256']==r['final_sha256']
 assert hashlib.sha256(initial.encode()).hexdigest()==r['initial_sha256']
 if initial!=wanted:
  trace=list(map(json.loads,Path(r['cli_trace']).read_text().splitlines()))
  assert any(t.get('exit')==0 and t.get('check',{}).get('hash')==r['final_sha256'] and t['check'].get('schema_version')==1 and len(t.get('argv',[]))>1 and t['check'].get('path')==t['argv'][1] for t in trace)
  assert all(t['binary_sha256']==plan['binary_sha256'] for t in trace if 'reader_report' in t)
  checks.append({'task_id':r['task_id'],'seed':r['seed'],'final_hash':r['final_sha256'],'actual_cli_check':True})
f=json.loads(Path('bench/results/mellum_focused_row_task_freeze_v1_20261204.json').read_text())
for name,h in f['source_union_sha256'].items():assert sha(name)==h,name
for host,name in f['plans'].items():assert sha(name)==f['plan_sha256'][host]
assert sha(plan['binary'])==plan['binary_sha256']
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Actual Pi SDK ideal dispatch of16 exposed Commons turns. Exact independent Python whole-document oracle and final-hash checks on changed files. Six zero-operation negative cases prove fixture preservation only, not live policy compliance. No model quality claim.','n':16,'pass':16,'complete':True,'model_calls':0,'controller_exit':0,'both_frozen_plan_hashes_verified':True,'source_union_files_verified':len(f['source_union_sha256']),'binary_verified':True,'plan_sha256':sha(p),'raw_sha256':sha(pool/'cpu.jsonl'),'changed_file_checks':checks,'candidate_gate':False}
with (pool/'cpu-proof.json').open('x') as out:json.dump(report,out,indent=2);out.write('\n')
shutil.copyfile('/private/tmp/incise-mellum-pi-row-task-focused-v12-cpu.log',pool/'cpu-controller.log');shutil.copyfile('/private/tmp/close-mellum-pi-row-task-v12-cpu.py',pool/'cpu-proof.py')
print(json.dumps({'n':16,'pass':16,'actual_final_hash_checks':len(checks),'frozen_union':len(f['source_union_sha256']),'candidate_gate':False}))
