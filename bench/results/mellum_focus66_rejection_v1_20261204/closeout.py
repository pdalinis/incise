from pathlib import Path
import json,hashlib,datetime,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as typed
assert sys.argv[1:]==['1'],'Require actually collected strict parent exit1'
p=Path('bench/mellum_pi_kb_v66_append_scope_focus_20261204_plan.json');plan=json.loads(p.read_text());pool=Path(plan['results_dir']);out=Path(__file__).resolve().parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==1 and rows[0]['task_id']=='fallback-paragraph-pair' and rows[0]['seed']==12
assert all(sha(n)==h for n,h in plan['source_sha256'].items())
terminal=json.loads((pool/'run-review-terminal.json').read_text());assert terminal['stopped'] and terminal['reviewed_cases']==[]
r=rows[0];decision=json.loads((pool/'review-fallback-paragraph-pair--s12.json').read_text());assert not decision['continue'] and len(decision['turn_reviews'])==1
review=decision['turn_reviews'][0];assert review['factual_pass'] and review['row_sha256']==workflow.digest_text(json.dumps(r,sort_keys=True,separators=(',',':'))) and review['reply_sha256']==workflow.digest_text(r['final_content'])
with (pool/'manual-reply-reviews.json').open('x') as f:json.dump([review],f,indent=2);f.write('\n')
prefix={**plan,'tasks':['fallback-paragraph-pair'],'seeds':[12],'name':'focus65_rejected_prefix_audit_only','scope':'Single completed actual failure only;26-plan stopped,25 unstarted. Audit does not resume or qualify.','diagnostic_only':True,'candidate_gate':False}
ap=out/'prefix-audit-plan.json'
with ap.open('x') as f:json.dump(prefix,f,indent=2);f.write('\n')
w=workflow.audit(ap.resolve(),pool/'manual-reply-reviews.json');t=typed.audit(ap.resolve());assert w['regraded_trials']==1 and w['pass']==0
for name,data in [('prefix-workflow-audit.json',w),('prefix-contract-audit.json',t)]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
labels=0
for n in pool.glob('*--run-cli.jsonl'):
 for line in n.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256' in q:assert q['binary_sha256']==plan['binary_sha256'];labels+=1
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Rejected exposed focused26 cohort after first unbound sequential canary. Actual parent exit1 collected,25 unstarted,no completed retry.','planned':26,'completed':1,'strict_pass':0,'incorrect_changed_final_documents':1,'factual_failures':0,'remaining_unstarted':25,'process_exit':1,'source_inputs_verified':len(plan['source_sha256']),'B2_reader_labels_verified':labels,'failure':'Actual guard refused wrong-root and wrong-child append targets;the model corrected only the first paragraph and reached the ten-turn cap before the second edit. Empty final reply contains no factual assertion but strict completion fails. Existing structural checker retains two explicit alignment infos. Backend/provider error records the aborted extra turn at the existing cap,not a separately established server crash.','wire_call_counts':[len(q.get('tool_calls',[])) for q in r.get('turns',[])],'elapsed_seconds':r['elapsed_s'],'output_tokens':r['completion_tokens'],'raw_sha256':sha(pool/'raw.jsonl'),'candidate_gate':False}
with (pool/'rejected-prefix-closeout-v1.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({k:report[k] for k in ['completed','strict_pass','remaining_unstarted','B2_reader_labels_verified','candidate_gate']})
