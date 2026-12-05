"""Admit one Pi cohort under unchanged per-host criteria and explicit release fallback."""
from pathlib import Path
import datetime,hashlib,json,shlex,subprocess,sys,urllib.request
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
kind=sys.argv[1];assert kind in ['original','independent']
p=Path('bench/mellum_pi_kb_regression_v45_original_20261204_plan.json' if kind=='original' else 'bench/mellum_pi_kb_independent5_v46_20261204_plan.json');d=read(p);pool=Path(d['results_dir']);n=56 if kind=='original' else 72
assert not (pool/'raw.jsonl').exists() and not (pool/'live-entry.json').exists()
freeze_path=Path('bench/results/mellum_pi_fallback_freeze_v1_20261204.json');f=read(freeze_path)
assert f['plans_sha256'][str(p)]==sha(p) and len(f['source_union_sha256'])==143
assert all(sha(p)==h for p,h in f['source_union_sha256'].items())
assert all(sha(p)==h for p,h in d['source_sha256'].items()) and sha(d['binary'])==d['binary_sha256']==f['binary_sha256']
gatepath=Path(d['entry_verification']);gate=read(gatepath);expected=72 if kind=='original' else 56
assert gate['candidate_gate'] and gate['pi']['n']==gate['pi']['pass']==expected
assert all(sha(p)==h for p,h in gate['evidence_sha256'].items())
cpu_path=pool/'cpu-dispatch-verification.json';cpu=read(cpu_path)
assert cpu['n']==cpu['mechanical_pass']==n and cpu['actual_model_calls']==0 and cpu['plan_sha256']==sha(p) and cpu['source_pins_match'] and cpu['process_exit']==0
checkpoint_path=Path('bench/results/mellum_checkpoint_before_full_v1_20261204.json');c=read(checkpoint_path);s=Path(c['model_path']).stat()
assert (s.st_size,s.st_ino,s.st_mtime_ns,s.st_ctime_ns)==tuple(c[k] for k in ['model_bytes','model_inode','model_mtime_ns','model_ctime_ns'])
process=c['process'];pid=str(process['pid']);assert subprocess.check_output(['ps','-p',pid,'-o','lstart='],text=True).strip()==process['started']
args=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','command='],text=True));assert args[0]==process['executable'] and sha(args[0])==process['executable_sha256']
assert all(args[args.index(k)+1]==v for k,v in process['nonsecret_inference_flags'].items())
get=lambda path:json.load(urllib.request.urlopen(d['endpoint'].removesuffix('/v1')+path,timeout=15))
assert get('/props')==d['runtime'] and all(not slot['is_processing'] for slot in get('/slots'))
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':f'Pi-only {kind}{n} cohort admission,not completed or release qualification. Prior cross-host scheduling replaced only under direct seven-hour fallback instruction.','plan':str(p),'plan_sha256':sha(p),'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'source_pins_checked':len(d['source_sha256']),'frozen_pi_union_files_checked':143,'freeze_sha256':sha(freeze_path),'entry_gate_sha256':sha(gatepath),'cpu_proof_sha256':sha(cpu_path),'checkpoint_sha256':sha(checkpoint_path),'model_idle_before_launch':True,'same_server_process_and_flags':True,'runtime_props_match':True,'actual_model_hosts_serial':True,'scheduling':'One actual model host at a time;Hermes CPU may overlap,all timings descriptive.','producer_sha256':sha(__file__),'candidate_gate':False}
with (pool/'live-entry.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps(report,indent=2))
