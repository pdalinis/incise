"""Audit only actually completed isolated diagnostics after parent terminal collection."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v6 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v3 import native_receipt
assert sys.argv[1:] in [['0'],['1']],'Supply actually collected diagnostic parent exit'
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();m=read('bench/mellum_pi_kb_diagnostic_v78_remaining_20261204_plan.json');pool=Path(m['results_dir']);terminal=read(pool/'closeout.json')
assert all(sha(n)==h for n,h in m['source_union_sha256'].items())
outcomes=list(map(json.loads,(pool/'outcomes.jsonl').read_text().splitlines()));assert len(outcomes)==terminal['recorded'];records=[]
for outcome in outcomes:
 pp=Path(outcome['child_plan']);p=read(pp);child=Path(p['results_dir']);rows=list(map(json.loads,(child/'raw.jsonl').read_text().splitlines()));assert len(rows)==1;r=rows[0];key=f"{r['task_id']}--s{r['seed']}";decision=read(child/f'review-{key}.json');assert decision['continue']==outcome['strict_review_pass'] and decision['raw_prefix_sha256']==sha(child/'raw.jsonl')
 reviews=decision['turn_reviews'];assert len(reviews)==1;review=reviews[0];n=native_receipt(r);reply=n['text'] if n else r.get('final_content','');assert review['row_sha256']==workflow.digest_text(json.dumps(r,sort_keys=True,separators=(',',':'))) and review['reply_sha256']==workflow.digest_text(reply)
 reviewpath=child/'manual-reply-reviews.json'
 with reviewpath.open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
 w=workflow.audit(pp.resolve(),reviewpath);t=typed.audit(pp.resolve());assert w['regraded_trials']==t['n']==1 and bool(w['pass'])==decision['continue']
 for name,data in [('workflow-audit.json',w),('contract-audit.json',t)]:
  with (child/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
 records.append({**outcome,'factual_pass':review['factual_pass'],'contract_gate':t['contract_gate'],'workflow_adjudication':review.get('workflow_adjudication'),'native_completion':n is not None,'elapsed_s':r['elapsed_s'],'output_tokens':r['completion_tokens'],'failures':decision['failures']})
complete=len(records)==m['planned_cases'] and not terminal['stopped'];assert (sys.argv[1]=='0')==complete
report={'auditor_sha256':sha(__file__),'observer_notes':'One read-only observer raced the creation of an empty raw file and exited;only the observer was restarted. Actual model parent/case was neither restarted nor retried.','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed single-seed failure investigation at unchanged rejected-focus76 source;all child positives/negatives and actual full-file/reply reviews retained. No retry,fresh/general accuracy,qualification continuation or RC claim.','planned':m['planned_cases'],'completed':len(records),'remaining_unstarted':m['planned_cases']-len(records),'actual_parent_exit':int(sys.argv[1]),'strict_review_passes':sum(r['strict_review_pass'] for r in records),'raw_workflow_passes':sum(r['raw_workflow_pass'] for r in records),'factual_passes':sum(r['factual_pass'] for r in records),'workflow_adjudications':sum(r['workflow_adjudication'] is not None for r in records),'incorrect_changed':[r['task_id'] for r in records if r['incorrect_changed']],'failed_cases':[r['task_id'] for r in records if not r['strict_review_pass']],'all_supplemental_contracts_pass':all(r['contract_gate'] for r in records),'native_completions':sum(r['native_completion'] for r in records),'mean_host_seconds':sum(r['elapsed_s'] for r in records)/len(records),'mean_output_tokens':sum(r['output_tokens'] for r in records)/len(records),'source_inputs_verified':len(m['source_union_sha256']),'scheduling':'One actual model controller at a time;CPU/package preparation overlapped. Host timing descriptive,not controlled decode tokens/sec.','candidate_gate':False,'records':records}
with (pool/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({k:v for k,v in report.items() if k not in ['records','scope']})
