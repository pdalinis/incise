"""Conjoin existing declared full/fresh audits; never alter scoring or raw rows."""
from pathlib import Path
import datetime,hashlib,json,subprocess,sys
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'bench'))
import mellum_host_regression_gate_v7 as paired
import mellum_kb_audit_v5 as pi_workflow
import mellum_kb_contract_audit_v1 as pi_contract
import mellum_hermes_normal_audit_v8 as hermes_original
import mellum_hermes_normal_audit_v9 as hermes_declared
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
canonical=lambda value:json.loads(json.dumps(value))
pi_full=ROOT/'bench/mellum_pi_kb_regression_v20_full_20261204_plan.json'
h_full=ROOT/'bench/mellum_hermes_normal_v32_full_20261204_plan.json'
pi_fresh=ROOT/'bench/mellum_pi_kb_independent4_v21_20261204_plan.json'
h_fresh=ROOT/'bench/mellum_hermes_normal_independent4_v35_20261204_plan.json'
plans={p:json.loads(p.read_text()) for p in [pi_full,h_full,pi_fresh,h_fresh]}
pipool=ROOT/plans[pi_fresh]['results_dir'];hpool=ROOT/plans[h_fresh]['results']['live']
required=[pipool/name for name in ['verification.json','workflow-verification.json','contract-verification.json','manual-reply-reviews.json','closeout.json']]+[hpool/name for name in ['verification.json','verification-v8.json','manual-reply-reviews.json','closeout.json']]
assert all(p.is_file() for p in required),'All complete current-source full/fresh components must exist before qualification'
output=ROOT/'bench/results/mellum_model_qualification_v3_20261204.json';assert not output.exists(),'Never overwrite qualification evidence'
freeze_path=ROOT/'bench/results/mellum_independent4_construction_v1_20261204/qualification-freeze.json';freeze=json.loads(freeze_path.read_text());assert all(sha(ROOT/p)==h for p,h in freeze['source_union_sha256'].items())
full=paired.build(pi_full,h_full);assert full['candidate_gate']
entry=ROOT/'bench/results/mellum_host_regression_v4_20261204.json';stored_entry=json.loads(entry.read_text())
assert {k:v for k,v in full.items() if k!='at'}=={k:v for k,v in stored_entry.items() if k!='at'}
pi=pi_workflow.audit(pi_fresh,pipool/'manual-reply-reviews.json');contract=pi_contract.audit(pi_fresh)
targets=ROOT/plans[h_fresh]['ambiguity_targets'];old=hermes_original.audit(h_fresh,'live',hpool/'manual-reply-reviews.json');hermes=hermes_declared.audit(h_fresh,'live',hpool/'manual-reply-reviews.json',targets)
for computed,path,keys in [
 (pi,pipool/'workflow-verification.json',['regraded_trials','pass','cases','families','seeds','candidate_gate']),
 (contract,pipool/'contract-verification.json',['n','cases','contract_gate']),
 (old,hpool/'verification-v8.json',['n','pass','cases','families','seeds','candidate_gate']),
 (hermes,hpool/'verification.json',['n','pass','cases','families','seeds','execution_gate','candidate_gate'])]:
 stored=json.loads(path.read_text())
 for key in keys:assert canonical(computed[key])==stored[key],f'Stored audit does not reproduce:{path.name}:{key}'
assert len(plans[pi_fresh]['tasks'])==36 and plans[pi_fresh]['seeds']==[4,5]
assert len(plans[h_fresh]['cases'])==72 and {c['seed'] for c in plans[h_fresh]['cases']}=={4,5}
assert pi['regraded_trials']==pi['pass']==contract['n']==72 and pi['candidate_gate'] and contract['contract_gate']
assert hermes['n']==hermes['pass']==72 and hermes['execution_gate'] and hermes['candidate_gate']
assert not pi['incorrect_changed'] and not pi['pending_reply_reviews']
assert all(c['pass'] for c in pi['cases']) and all(c['pass'] and not c['incorrect_changed'] and not c['unexpected_changes'] for c in hermes['cases'])
assert json.loads((pipool/'verification.json').read_text())['candidate_gate'] and json.loads((pipool/'verification.json').read_text())['contract_gate']
for result in [pi,hermes]:
 assert all(v['pass']/v['n']>=.9 for v in result['families'].values())
 assert all(v['pass']/v['n']>=.9 for v in result['seeds'].values())
 assert all(c['pass'] for c in result['cases'] if c['family']=='policy')
for p in [pipool/'closeout.json',hpool/'closeout.json']:assert json.loads(p.read_text())['component_candidate_gate'] and json.loads(p.read_text())['process_exit']==0
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Model qualification only at unchanged measured preview.1 source/binary before version metadata changes. Existing declared auditors and strict first-real-failure cohorts only; no new grading rules,case exclusions,retries or hidden regrading. Not a release candidate without package/version/source bridge,docs/site,platform CI and publication.','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'model_qualification_gate':True,'release_candidate_gate':False,'full':{'pi':full['pi'],'hermes':full['hermes']},'independent':{'pi':{'n':72,'pass':72,'seeds':[4,5],'contract_gate':True},'hermes':{'n':72,'pass':72,'seeds':[4,5],'original_v8_pass':old['pass'],'declared_v9_pass':hermes['pass']}},'total_scored_turns':272,'total_cases':264,'pass':272,'incorrect_changed_documents':[],'source_union_verified':len(freeze['source_union_sha256']),'evidence_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [*plans,freeze_path,entry,targets,*required]},'recipe_sha256':sha(__file__),'retained_failures':'All historical cohorts remain source-scoped and unchanged,including the Pi18 wrong-data first case and Hermes26 false completion count.'}
with output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(report,indent=2))
