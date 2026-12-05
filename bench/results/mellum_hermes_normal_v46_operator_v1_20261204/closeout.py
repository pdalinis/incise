from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,str(Path.cwd()/'bench'))
import mellum_hermes_normal_audit_v9 as auditor
import mellum_hermes_normal_audit_v8 as historical
p=Path('bench/mellum_hermes_normal_v46_repeated_clarification_20261204_plan.json');d=json.loads(p.read_text());pool=Path(d['results']['live']);summary=json.loads((pool/'summary.json').read_text());assert summary['recorded_turns']==2 and summary['stopped'] is None
rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];assert [(r['case_id'],r['turn']) for r in rows]==[(c['id'],n) for c in d['cases'] for n in range(1,len(c['turns'])+1)]
reviews=[]
for row in rows:
 decision=json.loads((pool/f"review-{row['case_id']}.json").read_text());assert decision['continue'];review=decision['turn_reviews'][0];assert review['factual_pass'] and review['row_sha256']==auditor.row_digest(row) and review['reply_sha256']==auditor.digest(row['final_content']);reviews.append(review)
rp=pool/'manual-reply-reviews.json'
with rp.open('x') as f:json.dump(reviews,f,indent=2);f.write('\n')
v8=historical.audit(p.resolve(),'live',rp)
with (pool/'v8-verification.json').open('x') as f:json.dump(v8,f,indent=2);f.write('\n')
v=auditor.audit(p.resolve(),'live',rp,Path(d['ambiguity_targets']));assert v['n']==v['pass']==2 and v['candidate_gate'] and v['execution_gate']
with (pool/'verification.json').open('x') as f:json.dump(v,f,indent=2);f.write('\n')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
fix=json.loads(Path('bench/results/mellum_repeated_clarification_v1_20261204/verification.json').read_text());assert all(sha(f)==h for f,h in fix['source_sha256'].items())
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed Hermes46 repeated clarification focused development retest only,not independent/full/RC qualification. Actual controller terminal exit0 must be collected before running this producer.','n':2,'pass':2,'process_exit':0,'manual_reviews':2,'actual_provider_requests':sum(len(r['provider_requests']) for r in rows),'incorrect_changed_documents':[],'raw_sha256':sha(pool/'raw.jsonl'),'verification_sha256':sha(pool/'verification.json'),'shared_fix_source_still_matches':True,'component_candidate_gate':True,'candidate_gate':False,'remaining':'Complete workflow and fresh-content qualification at final source,package/source bridge,docs/site/platform CI and publication.'}
with (pool/'closeout.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps(r,indent=2))
