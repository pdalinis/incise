from pathlib import Path
import datetime,hashlib,json,os,subprocess,sys
root=Path('/Users/peter/projects/fastmd');work=Path('/private/tmp/incise-mellum-paired-package-preflight-v1');python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python';group=sys.argv[1];out=root/'bench/results/mellum_paired_package_preflight_v1_20261204';out.mkdir(exist_ok=True)
env=dict(os.environ,INCISE_BIN=str(work/'target/release/incise'),CARGO_BUILD_JOBS='2');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
frozen=json.loads((root/'bench/results/mellum_independent2_host_freeze_v5_20261204.json').read_text())
def verify():
 assert all(sha(root/p)==v for p,v in frozen['source_union_sha256'].items());assert sha(frozen['binary'])==frozen['binary_sha256']
verify()
commands={
 'rust': [('format',['cargo','fmt','--all','--','--check'],work,{}),('clippy',['cargo','clippy','--workspace','--all-targets','--locked','--','-D','warnings'],work,{}),('rustdoc',['cargo','doc','--workspace','--no-deps','--locked'],work,{'RUSTDOCFLAGS':'-D warnings'}),('rust-tests',['cargo','test','--workspace','--locked'],work,{})],
 'python': [('python-invariants',[python,'bench/test_incise_ops.py'],work,{}),('differential',[python,'bench/difftest.py','-j','2'],work,{}),('schemas',[python,'bench/schematest.py'],work,{}),('replay',[python,'bench/replaycheck.py'],root,{}),('hermes-plugin',[python,'plugins/hermes/test_plugin.py'],work,{}),('sensenova-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_sensenova_*.py'],work,{}),('mellum-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py'],work,{})],
 'pi': [('pi-tests',['npm','test'],work/'plugins/pi',{}),('pi-typecheck',['npm','run','typecheck'],work/'plugins/pi',{})]
}[group]
results=[]
for name,args,cwd,extra in commands:
 log=out/(name+'.log');start=datetime.datetime.now(datetime.timezone.utc)
 with log.open('x') as stream:run=subprocess.run(args,cwd=cwd,env={**env,**extra},stdout=stream,stderr=subprocess.STDOUT)
 results.append({'name':name,'argv':args,'cwd':str(cwd),'exit_code':run.returncode,'elapsed_s':(datetime.datetime.now(datetime.timezone.utc)-start).total_seconds(),'log':str(log.relative_to(root)),'log_sha256':sha(log)})
 print(group,name,'exit',run.returncode,flush=True)
 if run.returncode:break
verify();result={'scope':'Private prospective paired-version preflight; not final RC/model qualification. Root source union and measured binary unchanged.','group':group,'checks':results,'complete':len(results)==len(commands),'pass':len(results)==len(commands) and all(r['exit_code']==0 for r in results),'frozen_sources_and_binary_unchanged':True,'candidate_gate':False}
with (out/(group+'-checks.json')).open('x') as f:json.dump(result,f,indent=2);f.write('\n')
raise SystemExit(0 if result['pass'] else 1)
