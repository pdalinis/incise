"""Require all three preregistered actual components; never promote a prefix."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v2 import native_receipt
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent;freeze=read('bench/results/mellum_final_pi_source_freeze_v5_20261204.json');assert all(sha(n)==h for n,h in freeze['source_sha256'].items())
components=[];allrows=[];labels=0;editing=[];requested_operations=0
for name,expected in [('independent10_v71',72),('regression_v72_studio',72),('regression_v73_original',56)]:
 pp=Path('bench/mellum_pi_kb_'+name+'_20261204_plan.json');p=read(pp);pool=Path(p['results_dir']);assert sha(pp)==freeze['plans_sha256'][str(pp)]
 rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==expected
 cases={c['id']:c for c in read(p['cases'])['cases']}
 for row in rows:
  count=len(cases[row['task_id']]['expected_operations'])
  if count:editing.append(row);requested_operations+=count
 assert [(r['task_id'],r['seed']) for r in rows]==[(task,seed) for seed in p['seeds'] for task in p['tasks']]
 assert read(pool/'run-review-terminal.json')['stopped'] is None and len(read(pool/'run-review-terminal.json')['reviewed_cases'])==expected
 terminal=read(pool/'model-parent-terminal.json');assert terminal['exit_code']==0 and terminal['raw_sha256']==sha(pool/'raw.jsonl')
 for r in rows:
  key=f"{r['task_id']}--s{r['seed']}";d=read(pool/f'review-{key}.json');assert d['continue'] and len(d['turn_reviews'])==1
  review=d['turn_reviews'][0];assert review['factual_pass'] and review['row_sha256']==workflow.digest_text(json.dumps(r,sort_keys=True,separators=(',',':')))
  native=native_receipt(r);reply=native['text'] if native else r.get('final_content','');assert review['reply_sha256']==workflow.digest_text(reply)
 w=workflow.audit(pp.resolve(),pool/'manual-reply-reviews.json');t=typed.audit(pp.resolve())
 assert w['regraded_trials']==expected and w['candidate_gate'] and w['factual_pass']==expected and not w['incorrect_changed'] and not w['pending_reply_reviews']
 assert t['n']==expected and t['contract_gate']
 for f in pool.glob('*--run-cli.jsonl'):
  for line in f.read_text().splitlines():
   q=json.loads(line)
   if 'binary_sha256' in q:assert q['binary_sha256']==freeze['binary_sha256'];labels+=1
 components.append({'plan':str(pp),'n':expected,'pass':w['pass'],'factual_pass':w['factual_pass'],'contract_gate':t['contract_gate'],'raw_sha256':sha(pool/'raw.jsonl'),'closeout_sha256':sha(pool/'closeout.json')});allrows.extend(rows)
assert len(allrows)==200 and sum(c['pass'] for c in components)>=190 and labels>0
assert sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Complete preregistered actual Pi independent72 plus Studio72 plus original56 at identical390-input source and unchanged local model/decoder. Developer-aware independent10,not blinded;exposed regressions newly measured. All actual row/reply/file/check/policy/wire/typed reviews retained. Not universal accuracy or controlled speed.','n':200,'pass':sum(c['pass'] for c in components),'components':components,'source_inputs_verified':len(freeze['source_sha256']),'B2_reader_labels_verified':labels,'binary_sha256':freeze['binary_sha256'],'native_completions':sum(native_receipt(r) is not None for r in allrows),'ordinary_model_completions':sum(native_receipt(r) is None for r in allrows),'mean_child_seconds':sum(r['elapsed_s'] for r in allrows)/200,'mean_output_tokens':sum(r['completion_tokens'] for r in allrows)/200,'model_qualification_gate':True,'release_candidate_gate':False,'remaining':'Final accurate root docs/site promotion and checks,regenerated matching-source archives,platform CI,then authorized publication. Full Hermes actual qualification remains unfinished;explicit preview scope only.'}
assert editing and requested_operations
report['editing_metrics']={'scope':'All requested editing workflows,including retained refusals/recovery and any requested no-op. Parent review waits excluded. Host time includes startup,prompt processing and tools;output throughput is not server decode tokens/second. Pi SDK token accounting and uncontrolled cache make these descriptive,not a fair host/model speed comparison.','workflows':len(editing),'requested_operations':requested_operations,'total_output_tokens':sum(r['completion_tokens'] for r in editing),'total_SDK_input_tokens':sum(r['input_tokens'] for r in editing),'mean_output_tokens_per_workflow':sum(r['completion_tokens'] for r in editing)/len(editing),'output_tokens_per_requested_operation':sum(r['completion_tokens'] for r in editing)/requested_operations,'mean_host_seconds_per_workflow':sum(r['elapsed_s'] for r in editing)/len(editing),'aggregate_end_to_end_output_tokens_per_second':sum(r['completion_tokens'] for r in editing)/sum(r['elapsed_s'] for r in editing)}
with (out/'model-verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({k:report[k] for k in ['n','pass','source_inputs_verified','B2_reader_labels_verified','model_qualification_gate','release_candidate_gate']})
