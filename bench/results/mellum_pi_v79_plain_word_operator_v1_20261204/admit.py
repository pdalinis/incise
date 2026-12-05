from pathlib import Path
import json,hashlib,datetime,subprocess,shlex,urllib.request
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=120)<datetime.datetime.fromisoformat('2026-12-05T12:55:47+00:00'),'Do not admit another actual canary without two minutes left in the user window'
planpath=Path('bench/mellum_pi_kb_v79_plain_word_focus_20261204_plan.json');p=read(planpath);pool=Path(p['results_dir']);assert not(pool/'raw.jsonl').exists() and not(pool/'live-entry.json').exists()
assert all(sha(n)==h for n,h in p['source_sha256'].items()) and sha(p['binary'])==p['binary_sha256']
rows=[json.loads(s) for s in (pool/'cpu.jsonl').read_text().splitlines()];assert len(rows)==1 and all(r['mechanical_pass'] for r in rows)
assert read(pool/'cpu-review-terminal.json')['stopped'] is None
c=read('bench/results/mellum_checkpoint_before_full_v1_20261204.json');st=Path(c['model_path']).stat()
assert (st.st_size,st.st_ino,st.st_mtime_ns,st.st_ctime_ns)==tuple(c[k] for k in ['model_bytes','model_inode','model_mtime_ns','model_ctime_ns'])
process=c['process'];pid=str(process['pid']);assert subprocess.check_output(['ps','-p',pid,'-o','lstart='],text=True).strip()==process['started']
argv=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','command='],text=True));assert argv[0]==process['executable'] and sha(argv[0])==process['executable_sha256']
assert all(argv[argv.index(k)+1]==v for k,v in process['nonsecret_inference_flags'].items())
get=lambda path:json.load(urllib.request.urlopen('http://127.0.0.1:8081'+path,timeout=15))
assert get('/props')==p['runtime'] and all(not s['is_processing'] for s in get('/slots'))

r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'One exposed plain-word actual entry admission only;not qualification. CPU1 actual exit0 collected separately.','plan_sha256':sha(planpath),'source_inputs_verified':len(p['source_sha256']),'model_server_unchanged_and_idle':True,'binary_sha256':p['binary_sha256'],'candidate_gate':False}
with (pool/'live-entry.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(r)
