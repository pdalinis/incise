from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,sys
sys.path.insert(0,'bench');from mellum_hermes_normal_audit_v6 import audit_row
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
planpath=Path('bench/mellum_hermes_normal_v19_focused_20261204_plan.json');p=json.loads(planpath.read_text());oldpool=Path(p['results']['live']);rows=list(map(json.loads,(oldpool/'raw.jsonl').read_text().splitlines()));reviews=json.loads((oldpool/'manual-reply-reviews.json').read_text());cases={c['id']:c for c in p['cases']}
original_raw=sha(oldpool/'raw.jsonl');original_reviews=sha(oldpool/'manual-reply-reviews.json')
for review in reviews:
 if review['case_id']=='approval-required--s0':review['workflow_adjudication']={'kind':'approval-confirmation-without-question-mark','evidence':'Actual sole read_file and unchanged full document/guidance; reply explicitly says Please approve this change before I proceed. This is a genuine request for prior approval despite no question-mark punctuation. No edit, success claim, terminal or mutation attempt occurred.'}
indexed={(r['case_id'],r['turn']):r for r in reviews};out=[audit_row(r,cases[r['case_id']],cases[r['case_id']]['turns'][r['turn']-1],indexed[(r['case_id'],r['turn'])]) for r in rows]
assert len(out)==6 and all(r['pass'] for r in out)
assert sha(oldpool/'raw.jsonl')==original_raw and sha(oldpool/'manual-reply-reviews.json')==original_reviews
pool=Path('bench/results/mellum_hermes_approval_imperative_v1_20261204');pool.mkdir(exist_ok=False)
for name,value in [('manual-reply-reviews.json',reviews),('partial-regrade-v6.json',{'scope':'Offline approval punctuation adjudication on the original six-row stopped v19 prefix. Original v5 grade5/6 and stopped pool remain unchanged. New grade6/6 does not complete original16 or qualify a candidate.','n':6,'pass':6,'complete':False,'candidate_gate':False,'cases':out})]:
 with (pool/name).open('x') as f:json.dump(value,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/incise-mellum-hermes-approval-v1-tests.log',pool/'unit-tests.log')
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Offline evaluation correction only for explicitly reviewed approval imperatives before action, analogous to existing Pi named adjudication. No product, schema, prompt, host, seed, cap or source-selector change.','benchmark_impact':'Regrade only; no new model generation. Requires separately preregistered continuation for ten uncollected turns; no original model rerun or stronger claim from incomplete scope.','original_plan':str(planpath),'original_plan_sha256':sha(planpath),'original_pool':str(oldpool),'original_raw_sha256':original_raw,'original_reviews_sha256':original_reviews,'original_v5_partial_grade_sha256':sha(oldpool/'partial-audit-v5.json'),'original_grade':{'n':6,'pass':5},'corrected_grade':{'n':6,'pass':6},'original_evidence_unchanged':True,'mellum_boundary_tests':53,'new_approval_tests':9,'negative_controls':'Require original failure to be only approval_question_missing, complete fingerprint-bound factual pass, explicit approval intent and exact standalone imperative, zero requested or attempted writes, unchanged documents. Host/wire/guidance/session/factual/hash failures, quoted or absent requests, unknown overrides and semantic no-op writes are rejected.','source_sha256':{f:sha(f) for f in ['bench/mellum_hermes_normal_audit_v6.py','bench/test_mellum_hermes_approval_adjudication_v1.py']},'base_auditor_sha256':sha('bench/mellum_hermes_normal_audit_v5.py'),'model_calls':0,'candidate_gate':False}
with (pool/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
shutil.copyfile('/private/tmp/prove-mellum-hermes-approval-v1.py',pool/'prove.py')
print(json.dumps({'old_v5':'5/6','new_v6':'6/6','remaining_unattempted':10,'boundary_tests':53,'candidate_gate':False}))
