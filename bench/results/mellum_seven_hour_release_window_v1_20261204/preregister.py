"""Record user-authorized seven-hour window and preregister Pi fallback qualification."""
from pathlib import Path
import datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path(__file__).resolve().parent
start=datetime.datetime(2026,12,5,5,55,47,tzinfo=datetime.timezone.utc);deadline=start+datetime.timedelta(hours=7)
def write(p,d):
 with Path(p).open('x') as f:json.dump(d,f,indent=2);f.write('\n')
write(out/'decision.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'user_instruction':'try for 7 more hours, a pi only with a hermes preview as a falllback after','window_started_utc':start.isoformat(),'deadline_utc':deadline.isoformat(),'deadline_pacific':'2026-12-05 04:55:47 PST','primary':'Continue trying to qualify full Pi and Hermes Mellum support during the seven-hour window.','authorized_fallback':'After deadline, publish Pi-qualified support with Hermes explicitly labelled preview if full Hermes qualification remains incomplete.','unchanged_quality':'Pi release still requires complete current-source original and independent repeated-seed qualification,exact documents,factual reports,zero incorrect changed documents,policy/refusal/hash checks,final package/source bridge,docs/site and platform CI. No failed Hermes evidence is regraded or marketed as qualification.','scheduling':'Prepare and run remaining Pi qualification while Hermes70 scripted preflight continues. One actual model host at a time. Source/decoding stay frozen within cohorts.','publication':'Nothing published before applicable gates. Prepare fallback before deadline;do not wait until then to begin Pi qualification.','scope_change_authority':'Direct latest user instruction takes precedence over earlier cross-host-only release scope in issue78. Per-host quality criteria retained.'})
pi=read('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json');pool=Path(pi['results_dir']);proof=read('bench/results/mellum_named_row_addition_v2_20261204/verification.json')
assert len(pi['source_sha256'])==138 and all(sha(p)==h for p,h in pi['source_sha256'].items()) and sha(pi['binary'])==pi['binary_sha256']
assert proof['pi_bridge']['source_sha256']==pi['source_sha256']
import sys
sys.path.insert(0,'bench');import mellum_kb_audit_v5
retained=mellum_kb_audit_v5.audit(Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json').resolve(),pool/'manual-reply-reviews.json')
assert retained['candidate_gate'] and retained['pass']==retained['regraded_trials']==72
write(out/'pi-studio-entry.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pi-only original-regression entry under seven-hour user-authorized release fallback;not release qualification or Hermes evidence.','pi':{'n':72,'pass':72,'raw_pass':70,'declared_adjudications':2},'source_inputs_verified':138,'source_sha256':pi['source_sha256'],'binary_sha256':sha(pi['binary']),'evidence_sha256':{str(pool/'closeout.json'):sha(pool/'closeout.json'),str(pool/'manual-reply-reviews.json'):sha(pool/'manual-reply-reviews.json'),'bench/results/mellum_named_row_addition_v2_20261204/verification.json':sha('bench/results/mellum_named_row_addition_v2_20261204/verification.json')},'candidate_gate':True,'release_candidate_gate':False})
plans=[]
for old,new,oldop,newop,entry,n in [
 ('mellum_pi_kb_regression_v43_original_20261204','mellum_pi_kb_regression_v45_original_20261204','mellum_pi_v43_operator_v1_20261204','mellum_pi_v45_operator_v1_20261204',str(out/'pi-studio-entry.json'),56),
 ('mellum_pi_kb_independent5_v44_20261204','mellum_pi_kb_independent5_v46_20261204','mellum_pi_v44_operator_v1_20261204','mellum_pi_v46_operator_v1_20261204',str(out/'pi-original-entry.json'),72)]:
  previous=Path('bench')/(old+'_plan.json');d=read(previous)
  assert all(sha(p)==h for p,h in d['source_sha256'].items()), 'Pi inputs must remain byte-identical;no silent repin'
  d.update(name=new,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),results_dir='bench/results/'+new,entry_verification=entry,
   executor_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
   benchmark_impact='No Pi model-facing change since byte-identical prior pins. New named protocol changes only release-entry scheduling for directly authorized Pi fallback. Same cases,fixtures,oracles,seeds,model,decoding,controller,SDK,hooks and graders. All actual outcomes remain newly measured.',
   scope=('Complete original exposed Pi56 regression at unchanged Pi runtime.' if n==56 else 'Independent5 Pi72,36 newly authored workflows x seeds6/7;model-unexposed before this registration.')+' Pi-only qualification component supporting either full paired release or authorized Pi release with Hermes preview;not globalRC alone.',
   decision_rule=f'Complete all{n} cases with exact whole-document,factual,final-hash,typed/structured contract and source audits. At least95%overall,90%each family and seed,all policy correct,zero incorrect changed documents. Existing first-real-failure stop and adjudication rules remain unchanged. Pi-only release additionally requires Studio,original,independent,final packages/source bridge,docs/site/platform CI. Hermes may ship only as explicit preview after deadline if unqualified.',
   scheduling='CPU dispatch may overlap Hermes70 scripted preflight. Actual Pi45 runs before Pi46;actual hosts serial. Hermes70 actual waits while Pi qualification uses model. CPU/I/O overlap means all timings descriptive.',
   prior_unused_protocol={'plan':str(previous),'reason':'No corresponding actual model exposure. Preserve prior CPU evidence and old cross-host entry dependencies. New named Pi-specific entry under explicit seven-hour user fallback;Pi source pins unchanged.'},
   release_window_decision=str(out/'decision.json'),
   source_epoch_declaration='Pi runtime pins byte-identical to prior registered source. Later Hermes-only scoped-cell,task and row repairs do not reach Pi. Independent5 content was authored before these Hermes fixes and remains model-unexposed. Developer knows earlier exposed failure classes;not developer-blind.')
  d['limitations'].append('Latest user authorizes Pi-only qualified release with explicit Hermes preview after seven-hour deadline. This changes host release scope and scheduling,not per-host tests or correctness criteria.')
  if n==72:
   d['case_order_declaration']={'scope':'Metadata corrected before outcomes to name actual unchanged task order. All36tasks and bothseeds unchanged.','tasks_in_order':d['tasks'],'reason':'Prior Pi44 human metadata named stale Studio task IDs;actual tasks/cases/source unchanged. No task prompt consulted for tuning.'}
  assert len(d['tasks'])*len(d['seeds'])==n
  path=Path('bench')/(new+'_plan.json');write(path,d);plans.append((path,d))
  operator=Path('bench/results')/newop;operator.mkdir();prior=Path('bench/results')/oldop
  for filename in ['assess.py','inspect-row.py','inspect-compact.py','wait-inspect.py','cpu-proof.py','closeout.py']:
   s=(prior/filename).read_text().replace(old,new).replace(oldop,newop).replace('pi43-original','pi45-original').replace('pi44-independent5','pi46-independent5')
   s=s.replace('mellum_original_regression_freeze_v2_20261204.json','mellum_pi_fallback_freeze_v1_20261204.json').replace('mellum_independent5_qualification_freeze_v2_20261204.json','mellum_pi_fallback_freeze_v1_20261204.json')
   s=s.replace('Original Hermes72 regression and new independent qualification, final version/package/CI/docs/site and publication.','Pi independent qualification and final version/package/CI/docs/site/publication;full Hermes qualification or explicit preview fallback at user deadline.')
   (operator/filename).write_text(s)
union={}
for _,d in plans:
 for p,h in d['source_sha256'].items():
  assert p not in union or union[p]==h;union[p]=h
assert len(union)==143
write('bench/results/mellum_pi_fallback_freeze_v1_20261204.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pi-specific source union for original45 and independent46,retained Studio40,under user-authorized fallback. No Hermes source qualification claim.','plans_sha256':{str(p):sha(p) for p,_ in plans},'source_union_sha256':union,'binary_sha256':sha(pi['binary']),'decision_sha256':sha(out/'decision.json')})
print(json.dumps({'deadline_utc':deadline.isoformat(),'pi_studio_reviewed_passes':72,'pi_source_union':143,'new_plans':[str(p) for p,_ in plans]}))
