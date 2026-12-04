from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,shutil,subprocess
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v2');out=root/'bench/results/mellum_paired_package_preflight_v5_20261204';out.mkdir();previous=root/'bench/results/mellum_paired_package_preflight_v4_20261204';python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=work/'target/release/incise'
# Tests name target/debug directly. This is an explicit identical binary copy, not a new debug build.
debug=work/'target/debug/incise';debug.parent.mkdir(parents=True);assert not debug.exists();shutil.copyfile(binary,debug);debug.chmod(0o755);assert sha(debug)==sha(binary)
needed=['bench/results/mellum_pi_kb_regression_v4_20261204/prose-check-sdk.json','bench/results/mellum_hermes_normal_v9_full_20261204_live/raw.jsonl','bench/results/mellum_hermes_normal_independent2_v4_20261204_cpu/raw.jsonl'];copied={}
for name in needed:
 target=work/name;target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();shutil.copyfile(root/name,target);assert sha(target)==sha(root/name);copied[name]=sha(target)
setup={'at':datetime.now(timezone.utc).isoformat(),'scope':'Correct private test-copy setup only. Retain failed v4 logs. Add exact same version2 executable at hard-coded debug test path and byte-identical archived receipt fixtures; no source/test/model/grading changes.','debug_path_binary_sha256':sha(debug),'release_binary_sha256':sha(binary),'copied_fixture_sha256':copied,'candidate_gate':False}
(out/'setup-correction.json').write_text(json.dumps(setup,indent=2)+'\n')
freeze=json.loads((root/'bench/results/mellum_independent3_host_freeze_v1_20261204.json').read_text());prep=json.loads((previous/'preparation.json').read_text())
def verify():
 for name,h in freeze['source_union_sha256'].items():assert sha(root/name)==h,name
 for name,h in prep['source_sha256'].items():assert sha(root/name)==h,name
 assert sha(binary)==sha(debug)==setup['release_binary_sha256']
verify()
checks=[('pi-tests',['npm','test'],work/'plugins/pi'),('mellum-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py'],work)]
def run(check):
 name,args,cwd=check;start=datetime.now(timezone.utc);log=out/(name+'.log')
 with log.open('x') as stream:r=subprocess.run(args,cwd=cwd,env=dict(os.environ,INCISE_BIN=str(binary)),stdout=stream,stderr=subprocess.STDOUT)
 result={'name':name,'argv':args,'cwd':str(cwd),'exit_code':r.returncode,'elapsed_s':(datetime.now(timezone.utc)-start).total_seconds(),'log_sha256':sha(log)};print(name,'exit',r.returncode,flush=True);return result
with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,checks))
verify();old=json.loads((previous/'checks.json').read_text());passed=[r for r in old['checks'] if r['exit_code']==0];assert len(passed)==3
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Retest only affected private Pi/Mellum groups after test-copy setup correction. Existing v4 Hermes847/type/config2 successes retained. All use matching plugin/binary private version2. Root measured CLI1/model source untouched. No new model or Rust build/RC qualification.','checks':results,'retained_passed_checks':passed,'original_failed_preflight':str(previous/'checks.json'),'original_failed_preflight_sha256':sha(previous/'checks.json'),'complete':True,'pass':all(r['exit_code']==0 for r in results),'root_sources_and_private_binary_unchanged':True,'candidate_gate':False}
with (out/'verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
shutil.copyfile(__file__,out/'retest.py')
raise SystemExit(0 if report['pass'] else 1)
