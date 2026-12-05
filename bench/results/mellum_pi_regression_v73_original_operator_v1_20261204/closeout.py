from pathlib import Path
import datetime,hashlib,json,shutil,sys
sys.path.insert(0,'bench')
import mellum_kb_audit_v5 as workflow
import mellum_kb_contract_audit_v1 as typed
from mellum_native_receipt_v2 import native_receipt
assert sys.argv[1:]==['0'],'Require collected actual process exit.'
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();planpath=Path('bench/mellum_pi_kb_regression_v73_original_20261204_plan.json');plan=json.loads(planpath.read_text());pool=Path(plan['results_dir'])
expected=len(plan['tasks'])*len(plan['seeds']);assert expected==56 and plan['seeds']==[0, 1]
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert len(rows)==expected
terminal=json.loads((pool/'run-review-terminal.json').read_text());assert terminal['stopped'] is None and len(terminal['reviewed_cases'])==expected
reviews=[]
for row in rows:
 key=f"{row['task_id']}--s{row['seed']}";decision=json.loads((pool/f'review-{key}.json').read_text());assert decision['continue'] and len(decision['turn_reviews'])==1
 review=decision['turn_reviews'][0];assert review['row_sha256']==workflow.digest_text(json.dumps(row,sort_keys=True,separators=(',',':')))
 receipt=native_receipt(row);reply=receipt['text'] if receipt else row.get('final_content','');assert review['reply_sha256']==workflow.digest_text(reply) and review['factual_pass']
 reviews.append(review)
assert [(r['task_id'],r['seed']) for r in rows]==[(task,seed) for seed in plan['seeds'] for task in plan['tasks']]
reviewpath=pool/'manual-reply-reviews.json';assert not reviewpath.exists();reviewpath.write_text(json.dumps(reviews,indent=2)+'\n')
w=workflow.audit(planpath.resolve(),reviewpath);c=typed.audit(planpath.resolve());assert w['regraded_trials']==w['pass']==expected and w['candidate_gate'] and c['n']==expected and c['contract_gate']
for name,data in [('workflow-verification.json',w),('contract-verification.json',c),('verification.json',{**w,'workflow_candidate_gate':w['candidate_gate'],'contract_gate':c['contract_gate'],'candidate_gate':w['candidate_gate'] and c['contract_gate']})]:
 path=pool/name;assert not path.exists();path.write_text(json.dumps(data,indent=2)+'\n')
freeze=json.loads(Path('bench/results/mellum_final_pi_source_freeze_v5_20261204.json').read_text());assert all(sha(p)==h for p,h in freeze['source_sha256'].items())
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Completed regression_v73_original final-source actual model workflows at preview.2/matchingB2. All actual displayed model/native completions manually inspected with prefix/row/reply-bound reviews; no completed-case retry. This is the regression_v73_original component only;not global RC. Developer-aware independent10 was model-unexposed before seal;Studio/original are exposed regressions.','plan':str(planpath),'plan_sha256':sha(planpath),'process_exit':0,'n':expected,'pass':expected,'raw_workflow_pass':sum(r['workflow_pass'] for r in rows),'native_completions':sum(native_receipt(r) is not None for r in rows),'model_written_completions':sum(native_receipt(r) is None for r in rows),'manual_reviews':len(reviews),'workflow_adjudications':sum('workflow_adjudication' in r for r in reviews),'incorrect_changed':w['incorrect_changed'],'contract_gate':c['contract_gate'],'source_union_verified':len(freeze['source_sha256']),'mean_host_seconds':w['mean_host_seconds_per_task'],'mean_output_tokens':w['mean_completion_tokens_per_task'],'scheduling':'CPU and I/O preparation may overlap this run; all host timing remains descriptive, with no controlled speed comparison. Parent manual-review waits are outside child elapsed_s.','recovered_refusals':[{'task_id':r['task_id'],'seed':r['seed'],'tool':t['name'],'error':str(t.get('content',''))[:700]} for r in rows for t in r['tool_results'] if t.get('is_error')],'raw_sha256':sha(pool/'raw.jsonl'),'candidate_gate':False,'component_candidate_gate':True,'remaining':'All remaining final200 components and final package/CI/docs/site/publication;full Hermes qualification or explicit preview fallback at user deadline.'}
(pool/'closeout.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k] for k in ['n','pass','raw_workflow_pass','native_completions','model_written_completions','manual_reviews','workflow_adjudications','contract_gate','mean_host_seconds','mean_output_tokens','candidate_gate']}))
