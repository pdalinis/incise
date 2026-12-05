from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_hermes_normal_audit_v8 as audit
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
pi=Path('bench/mellum_pi_kb_v39_typed_preservation_20261204_plan.json');d=json.loads(pi.read_text());pool=Path(d['results_dir']);rows=list(map(json.loads,(pool/'cpu.jsonl').read_text().splitlines()))
assert len(rows)==2 and all(r['mechanical_pass'] for r in rows)
assert [(r['task_id'],r['seed']) for r in rows]==[('metadata-nested',4),('metadata-nested',5)]
assert all(sha(p)==h for p,h in d['source_sha256'].items())
f=json.loads(Path('bench/results/mellum_typed_preservation_focus_freeze_v2_20261204.json').read_text());assert all(sha(p)==h for p,h in f['source_union_sha256'].items())
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Scripted ideal dispatch only;CPU terminal0 collected before this producer. No model accuracy claim.','process_exit':0,'plan_sha256':sha(pi),'n':2,'mechanical_pass':2,'source_pins_match':True,'raw_sha256':sha(pool/'cpu.jsonl'),'actual_model_calls':0,'candidate_gate':False,'producer_sha256':sha(__file__)}
with (pool/'cpu-dispatch-verification.json').open('x') as out:json.dump(r,out,indent=2);out.write('\n')
h=Path('bench/mellum_hermes_normal_v54_typed_preservation_20261204_plan.json');v=audit.audit(h.resolve(),'cpu',None);assert v['n']==v['pass']==2 and v['execution_gate'] and not v['candidate_gate']
with (Path(json.loads(h.read_text())['results']['cpu'])/'verification.json').open('x') as out:json.dump(v,out,indent=2);out.write('\n')
print(json.dumps({'pi_cpu':2,'hermes_cpu':v['pass'],'source_union_verified':len(f['source_union_sha256']),'actual_model_calls':0}))
