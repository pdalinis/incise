from pathlib import Path
import json,hashlib,datetime,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v6 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v3 import native_receipt
assert sys.argv[1:]==['1']
out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();pp=Path('bench/mellum_pi_kb_v76_intent_native_focus_20261204_plan.json');p=read(pp);pool=Path(p['results_dir']);rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));assert len(rows)==3 and sum(r['workflow_pass'] for r in rows)==2
assert all(sha(n)==h for n,h in p['source_sha256'].items())
reviews=[]
for i,row in enumerate(rows):
 d=read(pool/f"review-{row['task_id']}--s{row['seed']}.json");assert d['continue']==(i<2);review=d['turn_reviews'][0];n=native_receipt(row);reply=n['text'] if n else row['final_content'];assert review['factual_pass'] and review['row_sha256']==workflow.digest_text(json.dumps(row,sort_keys=True,separators=(',',':'))) and review['reply_sha256']==workflow.digest_text(reply);reviews.append(review)
with (pool/'manual-reply-reviews.json').open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
prefix={**p,'tasks':p['tasks'][:3],'seeds':[16],'scope':'Descriptive completed3 exposed focused prefix only;original12 incomplete/rejected and9 unstarted.','diagnostic_only':True,'candidate_gate':False};ap=out/'prefix-audit-plan.json'
with ap.open('x') as f:json.dump(prefix,f,indent=2);f.write('\n')
w=workflow.audit(ap.resolve(),pool/'manual-reply-reviews.json');t=typed.audit(ap.resolve());assert w['regraded_trials']==3 and w['pass']==2 and w['factual_pass']==3 and len(w['incorrect_changed'])==1
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Rejected exposed focus76,not qualification. Actual parent session6447 exit1 collected.','planned':12,'completed':3,'strict_pass':2,'factual_pass':3,'incorrect_changed_final_documents':1,'remaining_unstarted':9,'actual_parent_exit':1,'source_inputs_verified':len(p['source_sha256']),'failure':'Reopen Label folder was copied into a new unchecked root task,instead of unchecking the actual existing nested Label folder. The final reply truthfully reports insertion;that is still a requested-content failure.','native_question_successes':['intent-ambiguous-clear','intent-preserve-labels'],'raw_sha256':sha(pool/'raw.jsonl'),'candidate_gate':False,'next':'Separately preregister remaining28 exposed task diagnostics at unchanged source. No completion retry,qualification continuation or relaxation of release gates.'}
for name,data in [('prefix-workflow-audit.json',w),('prefix-contract-audit.json',t),('rejected-prefix-closeout-v1.json',r)]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
print({k:r[k] for k in ['completed','strict_pass','factual_pass','incorrect_changed_final_documents','remaining_unstarted','candidate_gate']})
