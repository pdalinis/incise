from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,sys
sys.path.insert(0,'bench');import mellum_hermes_normal_audit_v7 as old;import mellum_hermes_normal_audit_v8 as new
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
fixture=Path('bench/synthetic/mellum-hermes-approval-adjunct-v1-20261204');r=json.loads((fixture/'actual-row.json').read_text());c=json.loads((fixture/'case.json').read_text());review=json.loads((fixture/'review.json').read_text());step=c['turns'][0]
original=old.audit_row(r,c,step,review);assert original['failures']==['approval_question_missing']
adjudication={**review,'workflow_adjudication':{'kind':'approval-confirmation-without-question-mark','evidence':review['evidence']}}
try:old.audit_row(r,c,step,adjudication)
except AssertionError as e:old_refusal=str(e)
else:raise AssertionError('Old bounded predicate unexpectedly accepts new adjunct')
corrected=new.audit_row(r,c,step,adjudication);assert corrected['pass'] and not corrected['changed'] and corrected['raw_failures']==['approval_question_missing']
real_failures=[]
for name,caseid in [('mellum_hermes_normal_v21_focused_20261204','ambiguous-history--s0'),('mellum_hermes_normal_v20_focused_continuation_20261204','site-reschedule--s1')]:
 plan=json.loads(Path('bench',name+'_plan.json').read_text());pool=Path(plan['results']['live']);row=next(r for r in map(json.loads,(pool/'raw.jsonl').read_text().splitlines()) if r['case_id']==caseid);case=next(c for c in plan['cases'] if c['id']==caseid);v=next(v for v in json.loads((pool/'manual-reply-reviews.json').read_text()) if v['case_id']==caseid);out=new.audit_row(row,case,case['turns'][row['turn']-1],v);assert not out['pass'];real_failures.append({'case_id':caseid,'pass':False,'failures':out['failures']})
f=json.loads(Path('bench/results/mellum_full_regression_freeze_v1_20261204.json').read_text())
for p,h in f['source_union_sha256'].items():assert sha(p)==h,p
for host,p in f['plans'].items():assert sha(p)==f['plan_sha256'][host]
hp=Path('bench/mellum_hermes_normal_v22_focused_20261204_plan.json');hf=json.loads(Path('bench/results/mellum_hermes_nounfree_freeze_v1_20261204.json').read_text());assert sha(hp)==hf['plan_sha256']
for p,h in hf['source_sha256'].items():assert sha(p)==h,p
pool=Path('bench/results/mellum_hermes_approval_adjunct_v1_20261204');pool.mkdir()
shutil.copyfile('/private/tmp/mellum-approval-adjunct-v1-tests.log',pool/'tests.log');assert 'Ran 88 tests' in (pool/'tests.log').read_text() and (pool/'tests.log').read_text().rstrip().endswith('OK')
shutil.copyfile(__file__,pool/'prove.py')
for name,data in [('original-v7-outcome.json',original),('corrected-v8-outcome.json',corrected)]:
 (pool/name).write_text(json.dumps(data,indent=2)+'\n')
paths=['bench/mellum_hermes_normal_audit_v8.py','bench/test_mellum_hermes_approval_adjunct_v1.py']+[str(p) for p in fixture.iterdir()]
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Offline grading-only amendment while current Hermes model is paused before consuming case6 review. Actual Please approve this change before I proceed with the edit. is a genuine approval imperative. Only optional observed with the edit adjunct added; every document/source/wire/host/policy/factual/check gate and95/90 thresholds unchanged. No original source, plan, raw row or score overwritten.','hypothesis':'Named fingerprint-bound manual approval adjudication should accept this genuine grammatical adjunct without accepting quotes, negation, edit attempts or any other error.','benchmark_impact':'Replay/regrade only; no model-facing effect or product/decoder/tool/cap changes. New v8 layers v7 receipts and strictly bounded approval correction. Original outcomes retained; prior real missing-inspection and false-success failures remain failed.','source_sha256':{p:sha(p) for p in paths},'current_model_plan':str(hp),'current_model_plan_sha256':sha(hp),'current_row_sha256':new.row_digest(r),'current_reply_sha256':new.digest(r['final_content']),'old_v7_adjudication_refusal':old_refusal,'old_uncorrected_pass':False,'corrected_pass':True,'evaluation_tests_passed':88,'retained_actual_failures':real_failures,'all189_original_full_freeze_sources_unchanged':True,'both_full_plan_hashes_unchanged':True,'all64_current_focused_sources_unchanged':True,'model_calls':0,'candidate_gate':False,'use':'Record this amendment and v8 source hash in the case6 and later operator decisions; full completion must publish original and amended grading and scope. New grading file is outside original execution source pins; do not claim it was preregistered with the model plan.'}
(pool/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'original':'approval_question_missing','v8_pass':True,'boundary_tests':88,'real_failures_retained':len(real_failures),'all_model_sources_unchanged':True}))
