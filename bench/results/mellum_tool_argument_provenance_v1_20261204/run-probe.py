"""One non-mutating provenance request after the frozen cold sweep is complete."""
from pathlib import Path
import datetime, hashlib, json, shlex, subprocess, urllib.request
out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(path,value):
    with Path(path).open('x') as stream:
        json.dump(value,stream,indent=2);stream.write('\n')
decl=read(out/'declaration.json')
m=read(decl['expected_source_manifest'])
close=read(Path(m['results_dir'])/'closeout.json')
assert close['recorded']==close['planned']==20 and close['stopped'] is None
assert all(sha(p)==h for p,h in m['source_union_sha256'].items())
assert sha(out/'diagnostic-provider-request.json')==decl['diagnostic_request_sha256']
assert datetime.datetime.now(datetime.timezone.utc)<datetime.datetime.fromisoformat(m['deadline_utc'])
c=read('bench/results/mellum_checkpoint_before_full_v1_20261204.json')
stat=Path(c['model_path']).stat()
assert (stat.st_size,stat.st_ino,stat.st_mtime_ns,stat.st_ctime_ns)==tuple(c[k] for k in ['model_bytes','model_inode','model_mtime_ns','model_ctime_ns'])
proc=c['process'];pid=str(proc['pid'])
assert subprocess.check_output(['ps','-p',pid,'-o','lstart='],text=True).strip()==proc['started']
argv=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','command='],text=True))
assert argv[0]==proc['executable'] and sha(argv[0])==proc['executable_sha256']
assert all(argv[argv.index(k)+1]==v for k,v in proc['nonsecret_inference_flags'].items())
base='http://127.0.0.1:8081'
get=lambda route:json.load(urllib.request.urlopen(base+route,timeout=15))
assert get('/props')==m['runtime'] and all(not s['is_processing'] for s in get('/slots'))
write(out/'admission.json',{
    'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'same_model_process_and_flags':True,'source_inputs_verified':len(m['source_union_sha256']),
    'runtime_props_match':True,'actual_host_serial':True,'planned_actual_requests':1,
    'producer_sha256':sha(__file__),'declaration_sha256':sha(out/'declaration.json'),
    'request_sha256':sha(out/'diagnostic-provider-request.json'),'candidate_gate':False,
})
def post(route,body,timeout=180):
    req=urllib.request.Request(base+route,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        return response.read()
request=read(out/'diagnostic-provider-request.json')
started=datetime.datetime.now(datetime.timezone.utc)
try:
    raw=post('/v1/chat/completions',request)
    (out/'http-response.json').write_bytes(raw)
    response=json.loads(raw)
    tokens=response['__verbose']['tokens']
    assert isinstance(tokens,list) and tokens and all(type(t) is int for t in tokens)
    decoded=post('/detokenize',{'tokens':tokens,'special':True},timeout=30)
    (out/'detokenize-response.json').write_bytes(decoded)
    text=json.loads(decoded)['content']
    (out/'raw-generated.txt').write_text(text)
    write(out/'collection.json',{
        'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope':'One actual nonstream/debug provenance request; no edits, retries or old-output reconstruction. Raw generated tokens decoded independently of tool parsing. Manual comparison remains required.',
        'actual_inference_requests':1,'detokenize_requests':1,'raw_token_count':len(tokens),
        'elapsed_s':(datetime.datetime.now(datetime.timezone.utc)-started).total_seconds(),
        'response_sha256':sha(out/'http-response.json'),'raw_generated_sha256':sha(out/'raw-generated.txt'),
        'finish_reason':response['choices'][0]['finish_reason'],
        'parsed_tool_calls':response['choices'][0]['message'].get('tool_calls'),
        'candidate_gate':False,'release_candidate_gate':False,
    })
    print(json.dumps(read(out/'collection.json')))
except BaseException as error:
    write(out/'collection-error.json',{
        'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'error':f'{type(error).__name__}: {error}',
        'inference_requests_attempted':1,'retry_permitted':False,'candidate_gate':False,
    })
    raise
