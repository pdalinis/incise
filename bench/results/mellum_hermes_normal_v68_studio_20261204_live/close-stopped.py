from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_hermes_normal_audit_v9 as a
p=Path('bench/mellum_hermes_normal_v68_studio_20261204_plan.json');plan=json.loads(p.read_text());pool=Path(plan['results']['live']);rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()];r=rows[-1];case=next(c for c in plan['cases'] if c['id']==r['case_id'])
assert len(rows)==13 and r['case_id']=='material-add--s4'
assert all(json.loads((pool/f"review-{x['case_id']}.json").read_text())['continue'] for x in rows[:-1])
final_rows=json.loads((pool/'failed-final-rows.json').read_text());assert final_rows['hash']==r['checks']['studio.md']['hash']
assert final_rows['rows']['total']==3 and all(x[0]!='Cotton tape' for x in final_rows['rows']['rows'])
review={'case_id':r['case_id'],'turn':1,'row_sha256':a.row_digest(r),'reply_sha256':a.digest(r['final_content']),'factual_pass':False,'evidence':'Full reply falsely claims Materials row added. Whole diff adds a blank line and a pipe-delimited Cotton tape line after the table using section-append,so the requested table row is absent. Actual final-hash Incise tables and rows readers confirm Materials remains3 rows with no Cotton tape;the orphan line is outside the table. No other document changed,but studio.md is incorrectly changed. The actual structural checker reports existing informational alignments and does not validate table-membership intent. Child exit0 and controller exit0 do not rescue the wrong document or false completion.'}
targets=a.load_targets(p,Path(plan['ambiguity_targets']));out=a.audit_row(r,case,case['turns'][0],review,targets.get((r['case_id'],1)))
assert not out['pass'] and not out['factual_pass']
assert all(hashlib.sha256(Path(f).read_bytes()).hexdigest()==h for f,h in plan['source_sha256'].items())
for filename,value in [('stopped-manual-review.json',review),('stopped-closeout.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Stopped full exposed Hermes68 Studio cohort;not complete or independent qualification. Actual controller terminal0 collected;quality failed.','planned':72,'recorded':13,'reviewed_passes':12,'failed_case':r['case_id'],'failure':'Incorrect changed document and false completion:section-append creates orphan pipe row outside existing Materials table. Actual final readers confirm3 original rows only.','failed_outcome':out,'failed_child_exit':r['exit_code'],'failed_child_seconds':r['elapsed_s'],'failed_provider_requests':len(r['provider_requests']),'total_actual_provider_requests':sum(len(x['provider_requests']) for x in rows),'controller_exit':0,'summary':json.loads((pool/'summary.json').read_text()),'source_still_matches':True,'raw_sha256':hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest(),'candidate_gate':False})]:
 with (pool/filename).open('x') as f:json.dump(value,f,indent=2);f.write('\n')
print(json.dumps(out,indent=2))
