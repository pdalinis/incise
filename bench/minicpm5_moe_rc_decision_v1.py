#!/usr/bin/env python3
"""Record the RC decision only after complete immutable evidence and green source CI."""
import argparse,datetime,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def main(ci_id,artifact_id):
 out=ROOT/'bench/results/minicpm5_moe_rc_final029_20261206'
 assert not (out/'qualification.json').exists(),'Decision already recorded; create a new named record instead.'
 ci=[]
 for run_id in [ci_id,artifact_id]:
  result=json.loads(subprocess.check_output(['gh','run','view',str(run_id),'--json','databaseId,headSha,status,conclusion,url,jobs'],cwd=ROOT,text=True))
  if result['status']!='completed':raise SystemExit(f'CI {run_id} is still {result["status"]}; no qualification written.')
  assert result['conclusion']=='success' and all(j['conclusion']=='success' for j in result['jobs']),result
  ci.append(result)
 source='a799190f3b73cb7fa7723f880b176f49576b4a37';assert all(x['headSha']==source for x in ci)
 assert {'Rust stable / ubuntu-latest','Rust 1.85.0 / ubuntu-latest','Rust stable / macos-latest','Rust 1.85.0 / macos-latest','Pi package / ubuntu-latest','Pi package / macos-latest','Bench invariants','Differential oracle'} <= {j['name'] for j in ci[0]['jobs']}
 assert {'Package aarch64-apple-darwin','Package x86_64-apple-darwin','Package aarch64-unknown-linux-gnu','Package x86_64-unknown-linux-gnu','Package Hermes plugin','Validate RC package versions'} <= {j['name'] for j in ci[1]['jobs']}
 audit=load(out/'mechanical_audit.json');review=load(out/'narration_review.json')
 assert audit['mechanical_pass'] and audit['all_selected_cohorts_collected'] and not audit['findings']
 assert sum(x['attempted'] for x in audit['summaries'].values())==296
 assert all(x['verdict'].startswith('pass') for x in review['pools'].values()) and review['material_false_completion_claims']==review['missing_required_answers']==review['unapproved_or_wrong_scope_changes']==0
 for name,expected in audit['source_sha256'].items():assert sha(ROOT/name)==expected,name
 for pool,files in audit['pool_sha256'].items():
  for name,expected in files.items():assert sha(ROOT/pool/name)==expected,(pool,name)
 protected=['crates','Cargo.toml','Cargo.lock','.github/release-scope.json','.github/workflows','plugins/pi/package.json','plugins/pi/package-lock.json','plugins/pi/native']
 assert not subprocess.check_output(['git','-c','core.commitGraph=false','diff',source,'--',*protected],cwd=ROOT),'Source CI does not match current build inputs.'
 binary=ROOT/'target/release/incise';version='0.10.0-rc.1';assert subprocess.check_output([str(binary),'--version'],text=True).strip()=='incise '+version
 assert load(ROOT/'plugins/pi/package.json')['version']==version
 retention=[]
 for folder,count in [('minicpm5_moe_retention010_20261206',20),('minicpm5_moe_hermes_retention003_20261206',24)]:
  path=ROOT/'bench/results'/folder/'summary.json';r=load(path);assert r['identical'] is True and not r['findings'] and r['comparisons']==count;retention.append({'path':str(path.relative_to(ROOT)),'sha256':sha(path),'comparisons':count})
 archive=ROOT/'bench/results/minicpm5_moe_rc_archive007_20261206/summary.json';r=load(archive);assert all(x['all_exact'] for x in r['checks']) and sum(x['workflows'] for x in r['checks'])==22
 assert r['artifacts']['binary_sha256']==sha(binary)
 config=ROOT/'bench/results/minicpm5_moe_rc_config005_20261206/summary.json';c=load(config);assert c['all_exact'] is True and c['workflows']==4 and all(x['expected_dummy_key'] for x in c['auth_checks'])
 for name in ['batch_regression.json','budget_regression.json','audit_negative_checks.json']:assert load(out/name)
 for p in ['MINICPM5_MOE.md','.github/release-notes/v0.10.0-rc.1.md']:
  report=json.loads(subprocess.run([str(binary),'check',str(ROOT/p),'--json'],capture_output=True,text=True).stdout);assert report['status']=='clean',p
 report={'version':version,'model':'MiniCPM5-15B-A2.5B','endpoint':'https://api.modelbest.ai/v1','qualified_release_candidate':True,'decision_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'measured_source_commit':source,'source_sha256':audit['source_sha256'],'binary_sha256':sha(binary),'scope':'The exact documented ModelBest recipe, Pi SDK 1.7.0 and installed Hermes 0.23.6+1.g7decb5e local/gemma-tooling-v5 checkout. Source CI and artifact jobs match every runtime/build source input; later edits are evidence/documentation only. No generic upstream Hermes, local GGUF, alternate provider or unseen-task claim.','gates':{'full_structural':{'pi':'96/96','hermes':'96/96'},'authored_fresh':{'pi':'50/50','hermes':'50/50'},'retained_session_user_turns':{'pi':'10/10','hermes':'10/10'},'incorrect_changed_final_or_intermediate_documents':0,'material_false_completion_claims':0,'pi_unit_tests':311,'pi_runtime_checks':5,'actual_packaged_host_cpu_workflows':22,'actual_configuration_cpu_workflows':4,'prior_model_first_request_cpu_comparisons':44,'source_ci':'all jobs passed','native_artifact_targets':4},'ci':[{'id':x['databaseId'],'head_sha':x['headSha'],'url':x['url'],'conclusion':x['conclusion']} for x in ci],'retention':retention,'artifacts_tested':{'archive_summary':str(archive.relative_to(ROOT)),'archive_summary_sha256':sha(archive),'configuration_summary':str(config.relative_to(ROOT)),'configuration_summary_sha256':sha(config),'build_time_pending_manifests':'Historical smoke archives were built before qualification and correctly retain qualified:false. The final qualified bundle uses this decision and verifies runtime member identity.'},'evidence_sha256':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'limits':review['limitations']+['Actual-model trials use isolated copied fixtures and explicit tool compositions without ambient personal context or shared home state.','Hermes install-stamp identity is captured after the runs; it is a local checkout, not an upstream-release equivalence audit.'],'publication':'No package, tag, crate, website or GitHub Release published. Candidate source and archives are for review.'}
 for name,value in [('ci_source_validation.json',ci[0]),('ci_source_artifacts.json',ci[1]),('qualification.json',report)]: (out/name).write_text(json.dumps(value,indent=2)+'\n')
 print(json.dumps({'qualified_release_candidate':True,'path':str(out/'qualification.json')}))
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--ci',type=int,required=True);parser.add_argument('--artifacts',type=int,required=True);args=parser.parse_args();main(args.ci,args.artifacts)
