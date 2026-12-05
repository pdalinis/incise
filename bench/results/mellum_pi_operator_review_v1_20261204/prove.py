from pathlib import Path
from datetime import datetime,timezone
import copy,hashlib,importlib.util,json,shutil,tempfile
from unittest.mock import patch
helper=Path(__file__).with_name('review.py')
if not helper.is_file():helper=Path('/private/tmp/review-mellum-pi-v15-case.py')
spec=importlib.util.spec_from_file_location('pi_operator_review',helper);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
counts={};current_rows=current_reviews=current_plan=current_cases=None
for label,planpath,poolpath in [('focused16','bench/results/mellum_pi_row_task_combined_v1_20261204/offline-audit-plan.json','bench/results/mellum_pi_row_task_combined_v1_20261204'),('historical56','bench/mellum_pi_kb_regression_v10_20261204_plan.json','bench/results/mellum_pi_kb_regression_v10_20261204')]:
 plan=json.loads(Path(planpath).read_text());pool=Path(poolpath);rows=list(map(json.loads,(pool/'raw.jsonl').read_text().splitlines()));reviews={(r['task_id'],r['seed']):r for r in json.loads((pool/'manual-reply-reviews.json').read_text())};cases={c['id']:c for c in json.loads(Path(plan['cases']).read_text())['cases']};passed=0
 for row in rows:
  key=row['task_id'],row['seed'];review=reviews.get(key)
  if review is None:
   receipt=m.auditor.native_receipt(row);assert receipt
   review={'task_id':key[0],'seed':key[1],'reply_sha256':m.auditor.digest_text(receipt['text']),'row_sha256':m.auditor.digest_text(json.dumps(row,sort_keys=True,separators=(',',':'))),'factual_pass':True,'evidence':'Automatic existing actual SDK receipt verification for evaluator replay only; not a new human/model-written summary review.'}
  review={**review,'row_sha256':m.auditor.digest_text(json.dumps(row,sort_keys=True,separators=(',',':')))}
  result=m.assess(plan,cases[key[0]],row,review);assert result['continue'],(label,key,result);passed+=1
 assert passed==len(rows);counts[label]=passed
 if label=='focused16':current_rows=rows;current_reviews=reviews;current_plan=plan;current_cases=cases
row=current_rows[0];review=current_reviews[(row['task_id'],row['seed'])];controls={}
failed={**review,'factual_pass':False,'evidence':'Negative control only: simulated failed human factual review.'}
controls['failed_factual_review_stops']=not m.assess(current_plan,current_cases[row['task_id']],row,failed)['continue']
try:m.assess(current_plan,current_cases[row['task_id']],row,{**review,'row_sha256':'bad'})
except AssertionError:controls['row_fingerprint_mismatch_refuses']=True
try:m.assess(current_plan,current_cases[row['task_id']],row,{**review,'reply_sha256':'bad'})
except AssertionError:controls['reply_fingerprint_mismatch_refuses']=True
bad=copy.deepcopy(row);bad['provider_requests'][0]['payload']['max_tokens']=1
rv={**review,'row_sha256':m.auditor.digest_text(json.dumps(bad,sort_keys=True,separators=(',',':')))}
controls['wire_cap_deviation_stops']='wire_control:max_tokens' in m.assess(current_plan,current_cases[row['task_id']],bad,rv)['failures']
approval=current_rows[5];ar=current_reviews[(approval['task_id'],approval['seed'])];without={k:v for k,v in ar.items() if k!='workflow_adjudication'}
controls['raw_approval_failure_needs_explicit_manual_adjudication']=not m.assess(current_plan,current_cases[approval['task_id']],approval,without)['continue']
bad=copy.deepcopy(approval);bad['tool_calls'].append({'id':'negative-control-not-actual-model-call','function':{'name':'write','arguments':'{}'}})
rv={**ar,'row_sha256':m.auditor.digest_text(json.dumps(bad,sort_keys=True,separators=(',',':')))}
try:m.assess(current_plan,current_cases[bad['task_id']],bad,rv)
except AssertionError:controls['failed_mutation_attempt_cannot_be_adjudicated']=True
with tempfile.TemporaryDirectory() as folder:
 bad={**row,'cli_trace':str(Path(folder)/'absent.jsonl')};rv={**review,'row_sha256':m.auditor.digest_text(json.dumps(bad,sort_keys=True,separators=(',',':')))}
 with patch.object(m.auditor,'check_receipt',return_value=None):
  controls['missing_actual_final_hash_check_stops']='missing_actual_final_hash_check' in m.assess(current_plan,current_cases[row['task_id']],bad,rv)['failures']
assert len(controls)==7 and all(controls.values())
pool=Path('bench/results/mellum_pi_operator_review_v1_20261204');pool.mkdir();shutil.copyfile('/private/tmp/review-mellum-pi-v15-case.py',pool/'review.py');shutil.copyfile(__file__,pool/'prove.py')
r={'at':datetime.now(timezone.utc).isoformat(),'scope':'Operator publisher for future Pi v6 after-row gates. Replay only on actual current focused16 and historical original56, not new inference or current full-model qualification. Existing manual evidence/native receipts retained. Negative controls are simulated copies, never accuracy rows.','base_auditor_sha256':sha('bench/mellum_kb_audit_v5.py'),'helper_sha256':sha(pool/'review.py'),'replayed_recorded_passes':counts,'negative_controls':controls,'manual_requirement':'Inspect exact actual displayed reply/native receipt, complete document result and tool/check evidence before writing fingerprint-bound factual review or named approval adjudication. Helper never infers approval from a wording template.','additional_gates':['replay independent whole-document oracle','preserve/reproduce raw grades','actual final-hash check for changed document','actual wire seed/output/sampling/thinking controls','live-entry plan hash and frozen sources/binary','exact raw prefix order/hash','stop real missing/incorrect/factual/policy/check/wire failure before next case'],'model_calls':0,'candidate_gate':False}
(pool/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'replay':counts,'rejected_negative_controls':len(controls),'candidate_gate':False}))
