from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,platform,re,shlex,subprocess,urllib.request
root=Path.cwd();planpath=Path('bench/mellum_hermes_normal_v22_focused_20261204_plan.json');plan=json.loads(planpath.read_text());server='http://127.0.0.1:8081';before=json.load(urllib.request.urlopen(server+'/props'));assert before==plan['runtime'];assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(server+'/slots')))
model=Path(before['model_path']);initial=model.stat();start=datetime.now(timezone.utc)
with model.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
final=model.stat();assert (initial.st_ino,initial.st_size,initial.st_mtime_ns,initial.st_ctime_ns)==(final.st_ino,final.st_size,final.st_mtime_ns,final.st_ctime_ns)
process={}
try:
 pids=set(subprocess.check_output(['/usr/sbin/lsof','-nP','-t','-iTCP:8081','-sTCP:LISTEN'],text=True).split());assert len(pids)==1
 pid=next(iter(pids));executable=Path(subprocess.check_output(['/bin/ps','-p',pid,'-o','comm='],text=True).strip())
 process={'pid':int(pid),'executable':str(executable),'started':subprocess.check_output(['/bin/ps','-p',pid,'-o','lstart='],text=True).strip()}
 if executable.is_file():
  with executable.open('rb') as stream:process['executable_sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
 # Capture only numeric/enumerated performance options, never a full command,
 # environment, API keys, tokens, passwords or arbitrary argument values.
 words=shlex.split(subprocess.check_output(['/bin/ps','-p',pid,'-o','command='],text=True));flags={};skip=False
 allowed={'-c','--ctx-size','-np','--parallel','-ngl','--n-gpu-layers','--gpu-layers','-t','--threads','--threads-batch','--cache-ram','-b','--batch-size','-ub','--ubatch-size','-ctk','-ctv','--cache-type-k','--cache-type-v','-fa','--flash-attn'}
 for i,word in enumerate(words):
  if skip:skip=False;continue
  key=word.split('=',1)[0]
  if re.search(r'key|token|password|secret|credential',key,re.I):skip='=' not in word;continue
  if key not in allowed:continue
  value=word.split('=',1)[1] if '=' in word else words[i+1] if i+1<len(words) else ''
  if re.fullmatch(r'(?:-?\d+|on|off|auto|all|f16|f32|bf16|q[0-9a-z_]+)',value):flags[key]=value
 process['nonsecret_inference_flags']=flags
except Exception as error:process['probe_error_type']=type(error).__name__
assert json.load(urllib.request.urlopen(server+'/props'))==before
assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(server+'/slots')))
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Read-only current GGUF/runtime fingerprint after completed focused cohorts and before full-regression/independent model calls. This is not a retroactive claim that checkpoint bytes were hashed before the earlier focused runs. Same complete props instance pin remains unchanged. No model call, restart or settings change.','model_alias':before['model_alias'],'model_path':str(model),'model_sha256':digest,'model_bytes':initial.st_size,'model_inode':initial.st_ino,'model_mtime_ns':initial.st_mtime_ns,'model_ctime_ns':initial.st_ctime_ns,'hash_started_at':start.isoformat(),'hash_elapsed_s':(datetime.now(timezone.utc)-start).total_seconds(),'file_stat_unchanged_during_hash':True,'runtime_build_info':before['build_info'],'whole_runtime_props_sha256':hashlib.sha256(json.dumps(before,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'runtime_and_idle_verified_before_after':True,'process':process,'hardware':{'cpu':subprocess.check_output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'],text=True).strip(),'memory_bytes':int(subprocess.check_output(['/usr/sbin/sysctl','-n','hw.memsize'],text=True)),'macos':platform.mac_ver()[0],'architecture':platform.machine()},'candidate_gate':False}
out=Path('bench/results/mellum_checkpoint_before_full_v1_20261204.json')
with out.open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'model_sha256':digest,'model_bytes':initial.st_size,'hash_elapsed_s':report['hash_elapsed_s'],'hardware':report['hardware'],'server_unchanged_and_idle':True,'process_probe_available':'pid' in process,'candidate_gate':False}))
