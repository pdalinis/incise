"""Focused Pi admission requires scripted proof and unchanged pinned runtime."""
from pathlib import Path
import datetime,hashlib,json,shlex,subprocess,urllib.request
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=Path('bench/mellum_pi_kb_v54_registry_control_20261204_plan.json');d=read(p);pool=Path(d['results_dir']);fpath=Path('bench/results/mellum_registry_control_freeze_v1_20261204.json');f=read(fpath)
assert not (pool/'raw.jsonl').exists() and not (pool/'live-entry.json').exists()
assert f['plans_sha256'][str(p)]==sha(p) and all(sha(p)==h for p,h in f['source_union_sha256'].items())
assert all(sha(p)==h for p,h in d['source_sha256'].items()) and sha(d['binary'])==d['binary_sha256']==f['binary_sha256']
cpu=read(pool/'cpu-dispatch-verification.json');assert cpu['n']==cpu['mechanical_pass']==1 and cpu['process_exit']==0 and cpu['actual_model_calls']==0 and cpu['plan_sha256']==sha(p)
warm=read('bench/results/mellum_pi_kb_diagnostic_v52_remaining_20261204/closeout.json');assert warm['recorded']==35 and warm['stopped'] is None
proof=read('bench/results/mellum_registry_composition_replay_v1_20261204/verification.json');assert proof['changed_cases']==['recipe-child']
c=read('bench/results/mellum_checkpoint_before_full_v1_20261204.json');s=Path(c['model_path']).stat();assert (s.st_size,s.st_ino,s.st_mtime_ns,s.st_ctime_ns)==tuple(c[k] for k in ['model_bytes','model_inode','model_mtime_ns','model_ctime_ns'])
proc=c['process'];pid=str(proc['pid']);assert subprocess.check_output(['ps','-p',pid,'-o','lstart='],text=True).strip()==proc['started']
argv=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','command='],text=True));assert argv[0]==proc['executable'] and sha(argv[0])==proc['executable_sha256']
assert all(argv[argv.index(k)+1]==v for k,v in proc['nonsecret_inference_flags'].items())
get=lambda route:json.load(urllib.request.urlopen(d['endpoint'].removesuffix('/v1')+route,timeout=15));assert get('/props')==d['runtime'] and all(not s['is_processing'] for s in get('/slots'))
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed Pi54 corrected-registry warmcontrol1 admission only;not fresh/full/RC.','plan_sha256':sha(p),'source_union_verified':len(f['source_union_sha256']),'cpu_n':1,'cpu_pass':1,'cpu_process_exit':0,'same_model_process_and_flags':True,'runtime_props_match':True,'model_idle_before_launch':True,'actual_hosts_serial':True,'producer_sha256':sha(__file__),'candidate_gate':False}
with (pool/'live-entry.json').open('x') as stream:json.dump(r,stream,indent=2);stream.write('\n')
print(json.dumps(r))
