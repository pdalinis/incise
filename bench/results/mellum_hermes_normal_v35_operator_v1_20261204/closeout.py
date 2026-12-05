"""Close only a complete source-frozen Hermes29 cohort after terminal exit0 is collected."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,sys
sys.path.insert(0,str(Path.cwd()/'bench'))
import mellum_hermes_normal_audit_v9 as auditor
import mellum_hermes_normal_audit_v8 as historical
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_hermes_normal_independent4_v35_20261204_plan.json');plan=json.loads(planpath.read_text());pool=Path(plan['results']['live'])
summary=json.loads((pool/'summary.json').read_text());assert summary['recorded_turns']==72 and summary['stopped'] is None
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
assert [(r['case_id'],r['turn']) for r in rows]==[(c['id'],n) for c in plan['cases'] for n in range(1,len(c['turns'])+1)]
assert len(rows)==72 and len(plan['cases'])==72
reviews=[]
for case in plan['cases']:
 decision=json.loads((pool/f"review-{case['id']}.json").read_text());assert decision['continue'] and len(decision['turn_reviews'])==len(case['turns'])
 for review in decision['turn_reviews']:
  row=next(r for r in rows if (r['case_id'],r['turn'])==(review['case_id'],review['turn']))
  assert review['factual_pass'] and review['row_sha256']==auditor.row_digest(row) and review['reply_sha256']==auditor.digest(row['final_content'])
  reviews.append(review)
reviewpath=pool/'manual-reply-reviews.json'
with reviewpath.open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
targetpath=Path(plan['ambiguity_targets'])
v8=historical.audit(planpath.resolve(),'live',reviewpath)
with (pool/'verification-v8.json').open('x') as f:json.dump(v8,f,indent=2);f.write('\n')
verification=auditor.audit(planpath.resolve(),'live',reviewpath,targetpath)
assert verification['n']==verification['pass']==72 and verification['execution_gate'] and verification['candidate_gate']
assert all(v['n']==v['pass'] for v in verification['families'].values()) and all(v['n']==v['pass'] for v in verification['seeds'].values())
with (pool/'verification.json').open('x') as f:json.dump(verification,f,indent=2);f.write('\n')
freeze=json.loads(Path('bench/results/mellum_independent4_construction_v1_20261204/qualification-freeze.json').read_text());assert all(sha(p)==h for p,h in freeze['source_union_sha256'].items())
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Completed fresh independent4 Hermes29 72 single-turn cases at the frozen combined source. Developer-exposed by CPU preparation,model-unexposed before this cohort. Every final reply and complete result manually inspected with prefix/row/reply-bound reviews. Not global RC qualification.','plan':str(planpath),'plan_sha256':sha(planpath),'process_exit':0,'n':72,'pass':72,'cases':72,'manual_reviews':len(reviews),'resumed_turns':sum(bool(r['resumed_session_id']) for r in rows),'actual_provider_requests':sum(len(r['provider_requests']) for r in rows),'incorrect_changed_documents':[],'adjudications':sum('workflow_adjudication' in r for r in reviews),'reporting_clarity_limitations':'Retain manual review evidence and milestones: some correct compound edits have overly sparse final summaries. Their full tool receipts describe the edits. No changed factual criteria or hidden regrading.','recovered_refusals':[{'case_id':r['case_id'],'turn':r['turn'],'tool':t['name'],'content':t['content']} for r in rows for t in r['tool_results'] if t['is_error']],'source_union_verified':len(freeze['source_union_sha256']),'raw_sha256':sha(pool/'raw.jsonl'),'verification_sha256':sha(pool/'verification.json'),'verification_v8_sha256':sha(pool/'verification-v8.json'),'declared_targets_sha256':sha(targetpath),'timing_scope':'Descriptive child elapsed time under concurrent CPU/I/O work,including declared scripted preflight and private package checks; no controlled speed comparison.','component_candidate_gate':True,'candidate_gate':False,'remaining':'Conjunctive model qualification,final version/source bridge,docs/site/platform CI and publication.'}
with (pool/'closeout.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
with (pool/'closeout.py').open('x') as f:f.write(Path(__file__).read_text())
print(json.dumps({k:report[k] for k in ('n','pass','cases','manual_reviews','resumed_turns','actual_provider_requests','adjudications','candidate_gate')}))
