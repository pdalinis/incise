"""Run only after collecting the actual controller's terminal exit zero."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as contract
p=Path('bench/mellum_pi_kb_v32_repeated_clarification_20261204_plan.json');d=json.loads(p.read_text());pool=Path(d['results_dir']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==2
reviews=[]
for row in rows:
 v=json.loads((pool/f"review-{row['task_id']}--s{row['seed']}.json").read_text());assert v['continue'];reviews.extend(v['turn_reviews'])
rp=pool/'manual-reply-reviews.json'
with rp.open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
v=workflow.audit(p.resolve(),rp);c=contract.audit(p.resolve());assert v['candidate_gate'] and c['contract_gate'] and v['pass']==2
for name,value in [('workflow-verification.json',v),('contract-verification.json',c),('verification.json',{**v,'workflow_candidate_gate':v['candidate_gate'],'contract_gate':c['contract_gate'],'candidate_gate':v['candidate_gate'] and c['contract_gate']})]:
 with (pool/name).open('x') as f:json.dump(value,f,indent=2);f.write('\n')
freeze=json.loads(Path('bench/results/mellum_repeated_clarification_focus_freeze_v1_20261204.json').read_text());assert all(sha(p)==h for p,h in freeze['source_union_sha256'].items())
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed focused Pi32 repeated clarification recovery only,not full/fresh/RC. Actual controller exit0 collected before this producer.','n':2,'pass':2,'process_exit':0,'manual_reviews':len(reviews),'native_completions':sum(bool(r.get('native_completion')) for r in rows),'incorrect_changed_documents':[],'source_union_verified':len(freeze['source_union_sha256']),'raw_sha256':sha(pool/'raw.jsonl'),'verification_sha256':sha(pool/'verification.json'),'mean_host_seconds':sum(r['elapsed_s'] for r in rows)/2,'mean_output_tokens':sum(r['completion_tokens'] for r in rows)/2,'timing_scope':'Descriptive only,N2,operator waits excluded.','component_candidate_gate':True,'candidate_gate':False,'remaining':'Paired Hermes focus,broad current-source regressions,new independent qualification,packages/docs/CI/publication.'}
with (pool/'closeout.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps(r,indent=2))
