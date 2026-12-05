"""Create immutable successor plans; retain original cases, oracles and controls."""
import datetime,hashlib,json,pathlib,subprocess
ROOT=pathlib.Path.cwd();POOL=pathlib.Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
write=lambda p,d:pathlib.Path(p).open('x').write(json.dumps(d,indent=2)+'\n')
at=datetime.datetime.now(datetime.timezone.utc).isoformat();commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
pi_full='bench/mellum_pi_kb_regression_v17_full_20261204_plan.json'
pi_fresh='bench/mellum_pi_kb_independent3_v18_20261204_plan.json'
h_full='bench/mellum_hermes_normal_v28_full_20261204_plan.json'
h_fresh='bench/mellum_hermes_normal_independent3_v29_20261204_plan.json'
focused='bench/results/mellum_hermes_normal_v27_metadata_delete_20261204_live/verification.json'
pi_full_result='bench/results/mellum_pi_kb_regression_v17_full_20261204/verification.json'
pi_fresh_result='bench/results/mellum_pi_kb_independent3_v18_20261204/verification.json'
joint='bench/results/mellum_host_regression_v3_20261204.json'
plans={}
for oldpath,newpath,host,fresh in (
 ('bench/mellum_pi_kb_regression_v15_full_20261204_plan.json',pi_full,'pi',False),
 ('bench/mellum_pi_kb_independent3_v16_20261204_plan.json',pi_fresh,'pi',True),
 ('bench/mellum_hermes_normal_v26_full_20261204_plan.json',h_full,'hermes',False),
 ('bench/mellum_hermes_normal_independent3_v25_20261204_plan.json',h_fresh,'hermes',True)):
 p=json.loads(pathlib.Path(oldpath).read_text());name=pathlib.Path(newpath).stem.removesuffix('_plan')
 p.update(name=name,at=at,executor_commit=commit,
  hypothesis='The frozen combined Mellum source (complete child-heading conditions on both hosts and complete Hermes metadata deletion) meets exact-document, factual-report and guarded-check requirements across the unchanged '+('independent3 content/wording with repeated seeds2/3.' if fresh else 'original full regression with repeated seeds0/1.'),
  benchmark_impact='Targeted live remeasurement is required for the changed conditional/deletion surfaces. Both hosts additionally repeat the full regression and independent-content qualification at one frozen combined source. Existing source-specific model results remain historical; no completed-case retries within a cohort.',
  control='Preserve every original case, instruction, fixture, oracle, seed, runtime/sampling/model/binary/output cap and ordinary host tool composition from '+oldpath+'. Only execution source pins, admission evidence and explicitly declared grading provenance advance. 954 Hermes assertions,211 Pi tests/typecheck and105 evaluation tests pass. No product/executor/schema tuning between hosts or seeds.',
  scope=('Model-unexposed but developer-exposed independent3 wording/content and seeds2/3; CPU findings informed implementation, so this is not developer-blind. ' if fresh else 'Original exposed full development regression, seeds0/1. ')+'Normal installed host, exact Mellum alias, opt-in safe-routed; complete original scope and strict first-failure operator stopping retained. Not RC without all paired/fresh/package/CI/documentation/publication gates.')
 p['source_sha256']={f:sha(f) for f in p['source_sha256']}
 p['source_sha256']['bench/mellum_host_regression_gate_v7.py']=sha('bench/mellum_host_regression_gate_v7.py')
 assert sha(p['binary'])==p['binary_sha256']
 if host=='pi':
  p['results_dir']='bench/results/'+name
  p['entry_verification']=joint if fresh else focused
  p['sdk_cpu_proofs']='bench/results/mellum_pi_normal_child_condition_candidate_v3_20261204/verification.json'
  p['stopping_rule']=p['stopping_rule'].replace('CPU56 exact ideal execution first.','CPU'+('72' if fresh else '56')+' exact ideal execution first; this covers dispatch only. Normal-SDK conditional-hook proof is recorded separately, and every live case uses actual session.prompt and hooks.')
  p['prior_attempt']={'plan':oldpath,'plan_sha256':sha(oldpath),'reason':'New combined source epoch. Earlier full56 actual success and fresh72 dispatch-only CPU proof remain source-scoped; independent3 has no actual model exposure.'}
 else:
  p['results']={s:'bench/results/'+name+'_'+s for s in ('cpu','live')}
  p['entry_verifications']=[joint,pi_fresh_result] if fresh else [focused,pi_full_result]
  p['prior_attempt']={'plan':oldpath,'plan_sha256':sha(oldpath),'reason':'New combined source epoch. Hermes26 stopped at17/18 on a correct deletion with a false remaining-key count; all rows and failing review retained. Hermes25 fresh72 CPU is not current-source or model qualification.'}
  p['decision_rule']=('Require complete72 actual turns, all independent exact-document/factual/final-hash/wire/config/source/session/confinement audits; >=95% overall,>=90% every family and seed, all policy cases correct,zero incorrect changed documents. '+('The current full paired regression must qualify first. Both original v8 and predeclared target-receipt v9 outcomes are retained; no hidden regrading or case exclusions.' if fresh else 'Current focused Hermes27 and current full Pi17 must qualify before live launch. Use pinned v8 grading and strict first-failure stopping.')+' Independent-content paired qualification and final package/CI/docs/publication remain required for RC.')
  if fresh:
   p['auditor']='bench/mellum_hermes_normal_audit_v9.py'
   p['source_sha256']['bench/mellum_hermes_normal_audit_v9.py']=sha('bench/mellum_hermes_normal_audit_v9.py')
   p['source_sha256']['bench/test_mellum_hermes_declared_ambiguity_v1.py']=sha('bench/test_mellum_hermes_declared_ambiguity_v1.py')
   p['grading_revision']='Pre-exposure declarative ambiguity targets: v9 retains v8 cardinality/source/wire/session/byte/factual/check gates and accepts only actually observed native-search receipts matching every declared file/hash/path/line. Retain v8 outcomes separately. No model input or outcome threshold changes.'
   p['ambiguity_targets']='bench/results/mellum_declared_ambiguity_v2_20261204/ambiguity-targets.json'
 for field in ('host_sha256','fixture_sha256'):
  for f,h in p.get(field,{}).items():assert sha(f)==h,(field,f)
 plans[newpath]=p
# Validate all candidate files and preserved records before writing any plan.
for newpath,p in plans.items():assert not pathlib.Path(newpath).exists(),newpath
for newpath,p in plans.items():write(newpath,p)
sidecar=json.loads(pathlib.Path('bench/results/mellum_declared_ambiguity_v1_20261204/ambiguity-targets.json').read_text())
sidecar.update(plan=h_fresh,plan_sha256=sha(h_fresh))
sidepath=pathlib.Path(plans[h_fresh]['ambiguity_targets']);sidepath.parent.mkdir(exist_ok=True);write(sidepath,sidecar)
union={}
for p in plans.values():
 for f,h in p['source_sha256'].items():
  assert f not in union or union[f]==h
  union[f]=h
write(POOL/'freeze.json',{'at':at,'scope':'Combined-source qualification before either full/fresh host cohort is exposed. Focused Hermes27 has a separate already-preregistered screen. Independent3 is model-unexposed, developer-exposed. No release claim.',
 'executor_commit':commit,'plans':list(plans),'plan_sha256':{f:sha(f) for f in plans},'source_union_sha256':union,'binary_sha256':next(iter(plans.values()))['binary_sha256'],
 'grading_sidecar':str(sidepath),'grading_sidecar_sha256':sha(sidepath),'model_hosts_run_serially':True,'no_source_tuning_between_hosts_or_seeds':True,
 'joint_full_gate':'bench/mellum_host_regression_gate_v7.py','joint_full_gate_sha256':sha('bench/mellum_host_regression_gate_v7.py'),'joint_full_result':joint,
 'decision_rule':'Every original full and independent-content case/seed remains. >=95% overall,>=90% each family/seed,all policy correct,zero incorrect changed documents, actual final-hash child checks and factual prefix-bound manual reviews. Strict first-real-failure stopping. Final packages,CI,docs/site/publication still required.',
 'candidate_gate':False})
print(json.dumps({'plans':list(plans),'source_union':len(union),'actual_new_full_or_fresh_model_calls':0}))
