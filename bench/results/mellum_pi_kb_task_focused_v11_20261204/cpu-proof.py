from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,sys
sys.path.insert(0,'bench');from incise_ops import apply_op
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/mellum_pi_kb_task_focused_v11_20261204_plan.json');plan=json.loads(p.read_text());pool=Path(plan['results_dir']);rows=list(map(json.loads,(pool/'cpu.jsonl').read_text().splitlines()));cases={c['id']:c for c in json.loads(Path(plan['cases']).read_text())['cases']}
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
for f,h in plan['source_sha256'].items():assert sha(f)==h,f
assert sha(plan['binary'])==plan['binary_sha256']
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Actual Pi SDK ideal dispatch of16 exposed Commons turns. Whole-document Python oracles replayed; changed files have actual version-matched final-hash checker traces. Negative zero-operation cases prove fixture preservation, not live policy compliance. CPU execution is not model quality.','n':16,'pass':16,'complete':True,'model_calls':0,'controller_terminal_exit':0,'first_proof_attempt':'Required a binary_sha256 field on mutation/check trace records, but that observer field exists on reader records only. Corrected proof binds actual check hash/schema/path and parent-pinned observer/controller/binary, without changing any raw row or result.', 'source_pins_match':True,'binary_match':True,'plan_sha256':sha(p),'raw_sha256':sha(pool/'cpu.jsonl'),'changed_file_checks':checks,'candidate_gate':False}
with (pool/'cpu-proof.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/incise-mellum-pi-task-focused-v11-cpu.log',pool/'cpu-controller.log');shutil.copyfile('/private/tmp/close-mellum-pi-task-v11-cpu.py',pool/'cpu-proof.py')
print(json.dumps({'n':16,'pass':16,'changed_file_checks':len(checks),'candidate_gate':False}))
