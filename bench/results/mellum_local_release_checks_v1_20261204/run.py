from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess
root=Path.cwd();out=root/'bench/results/mellum_local_release_checks_v1_20261204';plan=json.loads((out/'plan.json').read_text());work=Path(plan['private_root']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();freeze=json.loads((root/'bench/results/mellum_combined_host_freeze_v2_20261204/freeze.json').read_text());prep=json.loads((work/'preparation.json').read_text());binary=work/'target/release/incise';binary_hash=sha(binary)
def verify():
 assert sha(root/'target/debug/incise')==freeze['binary_sha256']
 assert sha(binary)==binary_hash
 for rel,h in freeze['source_union_sha256'].items():assert sha(root/rel)==h,rel
 for rel,h in plan['legacy_replay_files_sha256'].items():assert sha(root/rel)==h and sha(work/rel)==h,rel
for rel,h in plan['legacy_replay_files_sha256'].items():
 src=root/rel;dst=work/rel;assert sha(src)==h
 if dst.exists():assert sha(dst)==h,rel
 else:dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
verify();env=dict(os.environ,CARGO_TARGET_DIR=plan['target_dir'],CARGO_BUILD_JOBS=str(plan['cargo_build_jobs']),RUSTDOCFLAGS='-D warnings',INCISE_BIN=str(binary));python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python'
versions={k:subprocess.check_output(v,text=True).strip() for k,v in {'cargo':['cargo','--version'],'rustc':['rustc','--version'],'python':[python,'--version']}.items()}
results=[]
for index,args in enumerate(plan['commands']):
 args=[python,*args[1:]] if args[0]=='python' else args
 verify();start=datetime.now(timezone.utc);log=out/f'{index+1:02d}.log'
 with log.open('x') as stream:result=subprocess.run(args,cwd=work,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=1800)
 results.append({'argv':args,'cwd':str(work),'exit_code':result.returncode,'elapsed_s':(datetime.now(timezone.utc)-start).total_seconds(),'log':str(log.relative_to(root)),'log_sha256':sha(log)});print(index+1,'exit',result.returncode,flush=True)
verify();r={'at':datetime.now(timezone.utc).isoformat(),'scope':'All eight preregistered local release checks in current private prospective2 source,isolated target. No root/measured CLI or package CLI overwrite,model call,platform CI,root-version change or RC claim.','plan_sha256':sha(out/'plan.json'),'toolchains':versions,'checks':results,'complete':len(results)==len(plan['commands']),'pass':all(r['exit_code']==0 for r in results),'legacy_replay_inputs_verified':plan['legacy_replay_files'],'frozen_model_inputs_verified':len(freeze['source_union_sha256']),'measured_cli_unchanged':True,'packaged_cli_unchanged':True,'private_rust_inputs_sha256':{rel:sha(work/rel) for rel in prep['source_sha256'] if rel.startswith('crates/') or rel in ('Cargo.toml','Cargo.lock')},'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
raise SystemExit(0 if r['pass'] else 1)
