from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v2 import native_receipt
assert sys.argv[1:]==['1'],'Require actually collected strict parent exit1'
pp=Path('bench/mellum_pi_kb_independent10_v71_20261204_plan.json');p=json.loads(pp.read_text());pool=Path(p['results_dir']);out=Path(__file__).resolve().parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==8 and sum(r['workflow_pass'] for r in rows)==7
assert all(sha(n)==h for n,h in p['source_sha256'].items());assert rows[-1]['task_id']=='loan-reopen' and rows[-1]['seed']==16
reviews=[]
for i,row in enumerate(rows):
 d=json.loads((pool/f"review-{row['task_id']}--s{row['seed']}.json").read_text());assert d['continue']==(i<7) and len(d['turn_reviews'])==1
 review=d['turn_reviews'][0];native=native_receipt(row);reply=native['text'] if native else row['final_content'];assert review['factual_pass'] and review['row_sha256']==workflow.digest_text(json.dumps(row,sort_keys=True,separators=(',',':'))) and review['reply_sha256']==workflow.digest_text(reply);reviews.append(review)
with (pool/'manual-reply-reviews.json').open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
prefix={**p,'tasks':p['tasks'][:8],'seeds':[16],'scope':'Descriptive completed8 prefix only;original72 incomplete/rejected and64 unstarted. No model rerun or qualification.','diagnostic_only':True,'candidate_gate':False};ap=out/'prefix-audit-plan.json'
with ap.open('x') as f:json.dump(prefix,f,indent=2);f.write('\n')
w=workflow.audit(ap.resolve(),pool/'manual-reply-reviews.json');t=typed.audit(ap.resolve());assert w['regraded_trials']==8 and w['pass']==7 and w['factual_pass']==8 and len(w['incorrect_changed'])==1
for name,data in [('prefix-workflow-audit.json',w),('prefix-contract-audit.json',t)]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
labels=0
for f in pool.glob('*--run-cli.jsonl'):
 for line in f.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256'in q:assert q['binary_sha256']==p['binary_sha256'];labels+=1
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Rejected valid frozen independent10 cohort,completed8 of72;7 strict passes,one incorrect changed document,64 unstarted. Parent exit1 collected. No current full accuracy or release qualification.','planned':72,'completed':8,'strict_pass':7,'factual_pass':8,'incorrect_changed_final_documents':1,'remaining_unstarted':64,'actual_parent_exit':1,'source_inputs_verified':len(p['source_sha256']),'B2_reader_labels_verified':labels,'failure':'Clear Label folder in Loan checklist was intended as uncheck in the frozen oracle;the model selected list_remove_item and deleted it,while preserving the checked Return copy. The final reply accurately reports deletion. Clear is ambiguous;this is not evidence of failure on an explicit uncheck instruction. Preserve the strict negative and its ambiguity caveat;do not invalidate or rewrite this case after exposure.','raw_sha256':sha(pool/'raw.jsonl'),'candidate_gate':False,'remaining':'Clarification/refusal for destructive interpretations of ambiguous state verbs;frozen next source tests,broad diagnostics and new valid qualification. No Studio72/original56 actual components admitted.'}
for name,data in [('rejected-prefix-closeout-v1.json',r),('model-parent-terminal.json',{'at':r['at'],'exit_code':1,'raw_sha256':sha(pool/'raw.jsonl')})]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
print({k:r[k] for k in ['completed','strict_pass','factual_pass','incorrect_changed_final_documents','remaining_unstarted','candidate_gate']})
