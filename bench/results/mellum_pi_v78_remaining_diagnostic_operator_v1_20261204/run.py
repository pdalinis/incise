"""Run isolated, preregistered exposed diagnostic cases; never qualify a release.

Each existing strict v6 child still stops on its first failed review. The parent
records that negative outcome and advances to another independently copied task.
It never retries a completed case or converts a negative review into a pass.
"""
from pathlib import Path
import datetime,hashlib,json,os,shlex,subprocess,sys,urllib.request
root=Path.cwd();out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
manifestpath=Path('bench/mellum_pi_kb_diagnostic_v78_remaining_20261204_plan.json');m=read(manifestpath);pool=Path(m['results_dir'])
assert m['diagnostic_only'] is True and m['candidate_gate'] is False
cpu=read(m['cpu_preflight']);assert sha(m['cpu_preflight'])==m['cpu_preflight_sha256'] and cpu['n']==cpu['mechanical_pass']==28 and cpu['process_exit']==0
scripted=read(m['scripted_preflight']);assert sha(m['scripted_preflight'])==m['scripted_preflight_sha256'] and scripted['sdk_sessions']==68 and scripted['actual_model_calls']==0
assert all(sha(p)==h for p,h in m['source_union_sha256'].items())
assert all(sha(p)==h for p,h in m['child_plans_sha256'].items())
rejected=read('bench/results/mellum_pi_kb_v76_intent_native_focus_20261204/rejected-prefix-closeout-v1.json');assert rejected['completed']==3 and rejected['strict_pass']==2 and rejected['candidate_gate'] is False
assert not (pool/'outcomes.jsonl').exists() and not (pool/'closeout.json').exists()
c=read('bench/results/mellum_checkpoint_before_full_v1_20261204.json');st=Path(c['model_path']).stat()
assert (st.st_size,st.st_ino,st.st_mtime_ns,st.st_ctime_ns)==tuple(c[k] for k in ['model_bytes','model_inode','model_mtime_ns','model_ctime_ns'])
process=c['process'];pid=str(process['pid']);assert subprocess.check_output(['ps','-p',pid,'-o','lstart='],text=True).strip()==process['started']
argv=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','command='],text=True));assert argv[0]==process['executable'] and sha(argv[0])==process['executable_sha256']
assert all(argv[argv.index(k)+1]==v for k,v in process['nonsecret_inference_flags'].items())
get=lambda path:json.load(urllib.request.urlopen('http://127.0.0.1:8081'+path,timeout=15))
assert get('/props')==m['runtime'] and all(not s['is_processing'] for s in get('/slots'))
admission={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed diagnostic coverage only;no candidate/full/fresh gate.','manifest_sha256':sha(manifestpath),'source_union_verified':len(m['source_union_sha256']),'same_model_process_and_flags':True,'runtime_props_match':True,'actual_hosts_serial':True,'candidate_gate':False}
with (pool/'admission.json').open('x') as stream:json.dump(admission,stream,indent=2);stream.write('\n')
outcomes=[];stopped=None
try:
    for planpath in m['child_plans_sha256']:
        assert all(sha(p)==h for p,h in m['source_union_sha256'].items())
        if datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=120)>=datetime.datetime.fromisoformat(m['deadline_utc']):
            stopped='User release-window deadline reached before another diagnostic case.';break
        plan=read(planpath);child=Path(plan['results_dir']);assert not (child/'raw.jsonl').exists()
        with (child/'live-entry.json').open('x') as stream:
            json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Grounded diagnostic plan identity linked before this case to actual shared source/runtime admission;not qualification.','plan_sha256':sha(planpath),'shared_admission_sha256':sha(pool/'admission.json'),'candidate_gate':False},stream,indent=2);stream.write('\n')
        assert all(not s['is_processing'] for s in get('/slots'))
        with (child/'controller.stdout').open('x') as stdout,(child/'controller.stderr').open('x') as stderr:
            result=subprocess.run([sys.executable,'bench/mellum_kb_pi_v8.py','run','--plan',planpath],
                env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},stdout=stdout,stderr=stderr)
        rows=list(map(json.loads,(child/'raw.jsonl').read_text().splitlines())) if (child/'raw.jsonl').exists() else []
        if len(rows)!=1 or result.returncode not in [0,1]:
            stopped='Unexpected execution failure;no diagnostic continuation without one recorded row.';break
        row=rows[0];key=f"{row['task_id']}--s{row['seed']}";review=read(child/f'review-{key}.json')
        assert review['raw_prefix_sha256']==sha(child/'raw.jsonl')
        assert (result.returncode==0)==review['continue']
        record={'task_id':row['task_id'],'seed':row['seed'],'process_exit':result.returncode,
            'strict_review_pass':review['continue'],'raw_workflow_pass':row['workflow_pass'],
            'mechanical_pass':row['mechanical_pass'],'incorrect_changed':row['incorrect_changed'],
            'factual_pass':review['turn_reviews'][0]['factual_pass'],'review_sha256':sha(child/f'review-{key}.json'),
            'raw_sha256':sha(child/'raw.jsonl'),'child_plan':planpath,'diagnostic_only':True,'candidate_gate':False}
        with (pool/'outcomes.jsonl').open('a') as stream:stream.write(json.dumps(record)+'\n')
        outcomes.append(record);print(json.dumps(record),flush=True)
finally:
    report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Exposed unchanged-source intent-veto remaining28 diagnostic sweep. Each isolated strict child and its real positive/negative review retained. Advancing after a negative is separately preregistered diagnostic coverage,not qualification continuation,pass or retry.','planned':len(m['child_plans_sha256']),'recorded':len(outcomes),'strict_review_passes':sum(r['strict_review_pass'] for r in outcomes),'incorrect_changed_cases':[r['task_id'] for r in outcomes if r['incorrect_changed']],'failed_cases':[r['task_id'] for r in outcomes if not r['strict_review_pass']],'stopped':stopped,'source_union_still_matches':all(sha(p)==h for p,h in m['source_union_sha256'].items()),'candidate_gate':False,'release_candidate_gate':False,'remaining':'Batch repairs after reviewing this entire sweep,then exposed regression and new sealed independent qualification;all release gates remain.'}
    with (pool/'closeout.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps(report),flush=True)
raise SystemExit(0 if stopped is None and len(outcomes)==len(m['child_plans_sha256']) else 1)
