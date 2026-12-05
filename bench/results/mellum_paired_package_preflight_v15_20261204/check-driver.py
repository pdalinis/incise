from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,subprocess
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v9');out=root/'bench/results/mellum_paired_package_preflight_v15_20261204';python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();prep=json.loads((out/'preparation.json').read_text());binary=work/'target/release/incise'
freeze=json.loads((root/'bench/results/mellum_studio_regression_freeze_v16_20261204.json').read_text())
def verify():
 for name,h in freeze['source_union_sha256'].items():assert sha(root/name)==h,name
 for name,h in prep['source_sha256'].items():assert sha(root/name)==h,name
 assert sha(binary)==prep['reused_unchanged_rust_build']['binary_sha256']
verify()
checks=[('hermes-plugin',[python,'plugins/hermes/test_plugin.py'],work),('pi-tests',['npm','test'],work/'plugins/pi'),('pi-typecheck',['npm','run','typecheck'],work/'plugins/pi'),('mellum-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py'],work),('private-matching-version-checks',[python,'-m','unittest','test_sensenova_config_check.ConfigTests.test_actual_cli','test_sensenova_cap_config_check_v1.CapConfigTests.test_main_reports_prerequisites_separately_from_dispatch','-v'],work/'bench')]
def run(check):
 name,args,cwd=check;start=datetime.now(timezone.utc);log=out/(name+'.log')
 with log.open('x') as stream:result=subprocess.run(args,cwd=cwd,env=dict(os.environ,INCISE_BIN=str(binary),PYTHONDONTWRITEBYTECODE='1',INCISE_TEST_HERMES_ROOT='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace'),stdout=stream,stderr=subprocess.STDOUT)
 record={'name':name,'argv':args,'cwd':str(cwd),'binary':str(binary),'exit_code':result.returncode,'elapsed_s':(datetime.now(timezone.utc)-start).total_seconds(),'log_sha256':sha(log)}
 print(name,'exit',result.returncode,flush=True);return record
with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,checks))
verify();report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Current copied plugin/unit/type checks in matching private prospective version2 plugin/binary context. The actual Hermes model cohort runs separately; no actual model call is part of these tests. Reused byte-identical existing Rust2 build explicitly, no new Rust build or global RC claim.','checks':results,'complete':len(results)==len(checks),'pass':all(r['exit_code']==0 for r in results),'frozen224_model_sources_and_root_preparation_inputs_unchanged':True,'candidate_gate':False}
with (out/'checks.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
raise SystemExit(0 if report['pass'] else 1)
