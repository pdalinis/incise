"""Audit the full isolated diagnostic without promoting it to qualification."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v2 import native_receipt
assert sys.argv[1:]==['0'],'Require the actually collected diagnostic parent exit.'
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
mp=Path('bench/mellum_pi_kb_diagnostic_v64_remaining_20261204_plan.json');m=read(mp);pool=Path(m['results_dir']);closed=read(pool/'closeout.json')
assert closed['planned']==closed['recorded']==26 and closed['stopped'] is None and closed['source_union_still_matches']
assert all(sha(n)==h for n,h in m['source_union_sha256'].items())
rows=[];reviews=[];lines=[];reader_labels=[]
for path,h in m['child_plans_sha256'].items():
 assert sha(path)==h;p=read(path);child=Path(p['results_dir']);content=(child/'raw.jsonl').read_text();assert len(content.splitlines())==1
 r=json.loads(content);key=f"{r['task_id']}--s{r['seed']}";d=read(child/f'review-{key}.json');assert len(d['turn_reviews'])==1
 review=d['turn_reviews'][0];assert review['row_sha256']==workflow.digest_text(json.dumps(r,sort_keys=True,separators=(',',':')))
 n=native_receipt(r);reply=n['text'] if n else r.get('final_content','');assert review['reply_sha256']==workflow.digest_text(reply)
 lines.append(content if content.endswith('\n') else content+'\n');rows.append(r);reviews.append(review)
 for line in Path(r['cli_trace']).read_text().splitlines():
  t=json.loads(line)
  if t.get('reader_report'):reader_labels.append(t.get('binary_sha256'))
assert len(rows)==26 and reader_labels and set(reader_labels)=={p['binary_sha256']}
with (pool/'raw.jsonl').open('x') as f:f.write(''.join(lines))
with (pool/'manual-reply-reviews.json').open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
aggregate=read(next(iter(m['child_plans_sha256'])));aggregate.update(tasks=[r['task_id'] for r in rows],seeds=[12],results_dir=str(pool),name='mellum_remaining26_diagnostic_aggregate_audit_only',scope='Aggregate exact one-row child bytes for audit only;not a new model run,qualification or resumption of rejected independent8.',diagnostic_only=True,candidate_gate=False)
ap=pool/'aggregate-audit-plan.json'
with ap.open('x') as f:json.dump(aggregate,f,indent=2);f.write('\n')
w=workflow.audit(ap.resolve(),pool/'manual-reply-reviews.json');c=typed.audit(ap.resolve())
for name,data in [('workflow-diagnostic-audit.json',w),('supplemental-contract-audit.json',c)]:
 with (pool/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
assert w['regraded_trials']==26 and w['pass']==closed['strict_review_passes'] and c['n']==26
terminal={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Actual diagnostic parent exit0 collected;negative children remain actual exit1. Completion of diagnostic coverage is not candidate qualification.','exit_code':0,'candidate_gate':False}
with (pool/'parent-terminal.json').open('x') as f:json.dump(terminal,f,indent=2);f.write('\n')
r={'at':terminal['at'],'scope':'Full26 exposed remaining independent8 tasks at repaired312-input source,seed12,isolated strict children. All positives/negatives and complete manual replies retained. Diagnostic only,not independent/fullRC or resumption.','n':26,'strict_pass':w['pass'],'raw_workflow_pass':sum(t['workflow_pass'] for t in rows),'incorrect_changed':sum(t['incorrect_changed'] for t in rows),'factual_failures':[q['task_id'] for q in reviews if not q['factual_pass']],'supplemental_dispatch_pass':c['structured_dispatch_pass'],'supplemental_scalar_pass':c['scalar_intent_pass'],'source_inputs_verified':len(m['source_union_sha256']),'B2_reader_labels_verified':len(reader_labels),'native_completions':sum(native_receipt(t) is not None for t in rows),'workflow_adjudications':sum('workflow_adjudication' in q for q in reviews),'raw_sha256':sha(pool/'raw.jsonl'),'parent_exit':0,'mean_host_seconds':w['mean_host_seconds_per_task'],'mean_output_tokens':w['mean_completion_tokens_per_task'],'timing_scope':'Descriptive;private CPU/SDK/I/O work may overlap. Operator review waits are outside child elapsed_s.','candidate_gate':False}
with (pool/'independent-diagnostic-verification-v1.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print({k:r[k] for k in ['n','strict_pass','raw_workflow_pass','incorrect_changed','factual_failures','supplemental_dispatch_pass','native_completions','mean_host_seconds','mean_output_tokens','candidate_gate']})
