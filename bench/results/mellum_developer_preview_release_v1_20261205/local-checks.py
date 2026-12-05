from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,os,json,datetime,hashlib
root=Path.cwd();out=Path(__file__).resolve().parent;work=Path('/private/tmp/incise-dev-preview-source-20261205');python='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python';binary=work/'target/debug/incise'
env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','INCISE_BIN':str(binary),'CARGO_TARGET_DIR':'/private/tmp/incise-dev-preview-010p2-build-20261205'}
checks=[('invariants',[python,'bench/test_incise_ops.py']),('differential',[python,'bench/difftest.py']),('schemas',[python,'bench/schematest.py']),('replay',[python,'bench/replaycheck.py']),('hermes',[python,'plugins/hermes/test_plugin.py']),('sensenova-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_sensenova_*.py']),('mellum-boundaries',[python,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py']),('pi',['npm','test','--prefix','plugins/pi']),('pi-typecheck',['npm','run','typecheck','--prefix','plugins/pi']),('pi-pack',['npm','run','pack:check','--prefix','plugins/pi'])]
def run(spec):
 name,argv=spec;log=out/(name+'.log')
 with log.open('x') as stream:r=subprocess.run(argv,cwd=work,env=env,stdout=stream,stderr=subprocess.STDOUT)
 result={'name':name,'argv':argv,'exit_code':r.returncode,'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()};print(json.dumps(result),flush=True);return result
with ThreadPoolExecutor(4) as pool:results=list(pool.map(run,checks))
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Final developer-preview deterministic source checks against fresh matching CLI in full isolated checkout. No model inference or model qualification.','private_root':str(work),'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'checks':results,'all_pass':all(r['exit_code']==0 for r in results),'model_qualification_gate':False}
(out/'local-verification.json').write_text(json.dumps(r,indent=2)+'\n');raise SystemExit(0 if r['all_pass'] else 1)
