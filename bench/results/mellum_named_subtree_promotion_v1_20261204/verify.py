"""Deterministic source-frozen plugin and evaluation checks; no model calls."""
from pathlib import Path
import concurrent.futures,datetime,hashlib,json,os,subprocess
out=Path(__file__).parent
hermes='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python'
commands={'pi':(['npm','test'],'plugins/pi'),'typecheck':(['npm','run','typecheck'],'plugins/pi'),'hermes':([hermes,'plugins/hermes/test_plugin.py'],'.'),'evaluation':([hermes,'-m','unittest','discover','-s','bench','-p','test_mellum_*.py'],'.')}
env=dict(os.environ,INCISE_BIN=str(Path('target/debug/incise').resolve()))
def run(pair):
 name,(args,cwd)=pair
 with (out/(name+'-v1.log')).open('x') as log:r=subprocess.run(args,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
 return name,r.returncode
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=dict(pool.map(run,commands.items()))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=['plugins/pi/extension/literal-requests.ts','plugins/pi/extension/safe-routed.ts','plugins/hermes/mellum_literal_plan.py','plugins/pi/test/literal-requests.test.ts','plugins/pi/test/prepared-writes.test.ts','plugins/pi/extension/literal-binding.ts','plugins/pi/test/literal-binding.test.ts','plugins/hermes/test_plugin.py']
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Deterministic complete named-descendant subtree promotion with actual numeric outline levels and guarded writes only; no actual model recovery measured.','commands':commands,'process_exits':results,'source_sha256':{p:sha(p) for p in paths},'binary_sha256':sha('target/debug/incise'),'logs_sha256':{p.name:sha(p) for p in out.glob('*-v1.log')},'producer_sha256':sha(__file__),'actual_model_calls':0,'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps(results));assert all(v==0 for v in results.values())
