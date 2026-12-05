from pathlib import Path
import datetime,hashlib,json,os,subprocess
root=Path('/Users/peter/projects/fastmd');work=Path('/private/tmp/incise-mellum-paired-package-preflight-v1');out=root/'bench/results/mellum_paired_package_preflight_v3_20261204';out.mkdir();python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
frozen=json.loads((root/'bench/results/mellum_independent2_host_freeze_v5_20261204.json').read_text());assert all(sha(root/p)==v for p,v in frozen['source_union_sha256'].items());assert sha(frozen['binary'])==frozen['binary_sha256']
checks=[('sensenova-boundaries-current-source',[python,'-m','unittest','discover','-s','bench','-p','test_sensenova_*.py'],root,root/'target/debug/incise'),('mellum-boundaries-current-source',[python,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py'],root,root/'target/debug/incise'),('private-matching-version-checks',[python,'-m','unittest','test_sensenova_config_check.ConfigTests.test_actual_cli','test_sensenova_cap_config_check_v1.CapConfigTests.test_main_reports_prerequisites_separately_from_dispatch','-v'],work/'bench',work/'target/release/incise')]
results=[]
for name,args,cwd,binary in checks:
 start=datetime.datetime.now(datetime.timezone.utc);log=out/(name+'.log')
 with log.open('x') as stream:run=subprocess.run(args,cwd=cwd,env=dict(os.environ,INCISE_BIN=str(binary)),stdout=stream,stderr=subprocess.STDOUT)
 results.append({'name':name,'argv':args,'cwd':str(cwd),'binary':str(binary),'binary_sha256':sha(binary),'exit_code':run.returncode,'elapsed_s':(datetime.datetime.now(datetime.timezone.utc)-start).total_seconds(),'log_sha256':sha(log)})
 print(name,'exit',run.returncode,flush=True)
 if run.returncode:break
assert all(sha(root/p)==v for p,v in frozen['source_union_sha256'].items());assert sha(frozen['binary'])==frozen['binary_sha256']
report={'scope':'Retest version-coupled boundary tests with matching CLI/plugin versions. Current source suites use measured development CLI1; two actual configuration checks also run against private paired version2. No claim all425 cases ran with private version2.','checks':results,'complete':len(results)==len(checks),'pass':len(results)==len(checks) and all(r['exit_code']==0 for r in results),'frozen_sources_and_binary_unchanged':True,'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
raise SystemExit(0 if report['pass'] else 1)
