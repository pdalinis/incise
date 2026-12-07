#!/usr/bin/env python3
"""Actual Pi SDK check: provider batches despite parallel_tool_calls=false."""
import importlib.util,json,os,shutil,subprocess,tempfile,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('host',ROOT/'bench/minicpm5_moe_rc_fresh_v1.py');host=importlib.util.module_from_spec(spec);spec.loader.exec_module(host)
def main():
 evidence=[]
 task=host.tasks()['fresh-compound-table-metadata'];fixture=ROOT/task['fixture']
 for reversed_order in [False,True]:
  work=Path(tempfile.mkdtemp(prefix='incise-minicpm5-moe-batch-')).resolve()
  for name in ['home','tmp','project']:(work/name).mkdir()
  path=work/'project'/task['fixture'];path.parent.mkdir(parents=True);shutil.copy2(fixture,path)
  calls=[{'id':'table-first','type':'function','function':{'name':'table_update_cell','arguments':json.dumps({'path':task['fixture'],'table':{'heading':'Services'},'where':{'Component':'relay'},'column':'Status','value':'ready'})}}, {'id':'metadata-second','type':'function','function':{'name':'frontmatter_set','arguments':json.dumps({'path':task['fixture'],'key':'revision','value':'4'})}}]
  if reversed_order:calls.reverse()
  requests=[]
  class Provider(BaseHTTPRequestHandler):
   def log_message(self,*_):pass
   def do_POST(self):
    payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(payload)
    message={'role':'assistant','content':None,'tool_calls':[{**c,'index':i} for i,c in enumerate(calls)]} if len(requests)==1 else {'role':'assistant','content':'CPU complete.'}
    finish='tool_calls' if len(requests)==1 else 'stop';base={'id':'cpu-batch','object':'chat.completion.chunk','created':0,'model':host.MODEL}
    body=('data: '+json.dumps({**base,'choices':[{'index':0,'delta':message,'finish_reason':None}]})+'\n\ndata: '+json.dumps({**base,'choices':[{'index':0,'delta':{},'finish_reason':finish}]})+'\n\ndata: [DONE]\n\n').encode()
    self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
  server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start();(work/'sandbox.sb').write_text(host.sandbox(work,server.server_port))
  env={k:os.environ[k] for k in ['PATH','HOME','LANG','USER','LOGNAME'] if k in os.environ};env.update(INCISE_BIN=str(ROOT/'target/release/incise'),INCISE_PROFILE='auto',TMPDIR=str(work/'tmp'))
  request={'mode':'run','cwd':str(work/'project'),'agentDir':str(work/'home'),'extension':str(ROOT/'plugins/pi/extension/index.ts'),'piSdk':str(ROOT/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js'),'endpoint':f'http://127.0.0.1:{server.server_port}/v1','model':{'id':host.MODEL,'samplingParams':{'parallel_tool_calls':False}},'tools':host.TOOLS,'prompt':'In `'+task['fixture']+'`: '+task['instruction'],'maxTurns':3,'recordProviderRequests':True}
  try:result=subprocess.run(['/usr/bin/sandbox-exec','-f',str(work/'sandbox.sb'),host.NODE,'--experimental-strip-types',str(ROOT/'bench/minicpm5_moe_pi_trial_v1.mjs')],input=json.dumps(request),text=True,capture_output=True,cwd=work/'project',env=env,timeout=40)
  finally:server.shutdown()
  parsed=[json.loads(x.removeprefix('PI_BENCH_RESULT=')) for x in result.stdout.splitlines() if x.startswith('PI_BENCH_RESULT=')]
  assert result.returncode==0 and parsed,(result.stdout,result.stderr)
  row=parsed[-1];results=row['tool_results'];assert len(results)==2,results
  assert all(r.get('parallel_tool_calls') is False for r in requests)
  text=path.read_text();assert '| relay     | ready' in text,text
  if reversed_order:assert results[0]['is_error'] and not results[1]['is_error'] and 'revision: 3\n' in text,results
  else:assert all(not x['is_error'] for x in results) and 'revision: 4\n' in text,results
  evidence.append({'reversed_order':reversed_order,'provider_requests':len(requests),'tool_results':results,'final_sha256':host.sha(path),'workdir':str(work)})
 print(json.dumps({'scope':'Actual Pi SDK with a CPU provider returning two tool calls in one response despite disabled parallel calls. Ordered writes complete; reversed writes refuse the premature second step. No inference.','checks':evidence}))
if __name__=='__main__':main()
