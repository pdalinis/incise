import hashlib,json,os,shutil,subprocess,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'bench'))
import sensenova_pi_release as driver
import ornith_full as host
import pi_composition as pi
plan=json.loads((root/'bench/sensenova_loop_9b_q8_pi_release_v1_20261130_plan.json').read_text())
args,private=driver.setup(plan);task=host.load_tasks()['add-row-aligned-short'];host.reset_sandbox(args.sandbox,task)
fixture=Path(args.sandbox)/task['fixture'];os.environ['SENSENOVA_ALLOWED_READ']=str(fixture)
requests=[]
class Provider(BaseHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_POST(self):
  data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(data);step=len(requests)-1
  names=[x['function']['name'] for x in data['tools']];assert 'read' in names
  if step==0:
   owned=[x for x in names if x!='read'];assert owned==['table_add_row_target'],names
   call={'id':'cli-bound','type':'function','index':0,'function':{'name':owned[0],'arguments':'{}'}}
  elif step==1:
   assert names==['read'],names
   call={'id':'cli-read','type':'function','index':0,'function':{'name':'read','arguments':json.dumps({'path':task['fixture']})}}
  else:call=None
  delta={'role':'assistant','tool_calls':[call]} if call else {'role':'assistant','content':'Completed.'}
  e={'id':'cli-cpu','object':'chat.completion.chunk','created':0,'model':data['model']}
  events=[{**e,'choices':[{'index':0,'delta':delta,'finish_reason':None}]},{**e,'choices':[{'index':0,'delta':{},'finish_reason':'tool_calls' if call else 'stop'}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}]
  body=(''.join('data: '+json.dumps(x)+'\n\n' for x in events)+'data: [DONE]\n\n').encode()
  self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start()
agent=private/'cli-agent';agent.mkdir();config=json.loads((root/plan['provider_example']).read_text());config['providers']['sensenova-local']['baseUrl']=f'http://127.0.0.1:{server.server_port}/v1';(agent/'models.json').write_text(json.dumps(config))
env=os.environ.copy();env.update(INCISE_BIN=str(private/'incise'),INCISE_PROFILE='safe-routed',PI_OFFLINE='1');env.pop('INCISE_MODEL_FAMILY',None)
flags=['--provider','sensenova-local','--model','sensenova-loop-9b-q8','--tools','read,table_*,list_*,section_*,frontmatter_*,md_*','--no-mcp','--no-skills','--no-context-files','--no-prompt-templates','--no-extensions','-e',str(private/'entry.ts'),'--offline','--approve','--no-session']
command=[shutil.which('node'),str(root/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/cli.js'),'--agent-dir',str(agent),*flags,'-p',pi.prompt_for(task,host.read_text(root/task['fixture']))]
try:
 result=subprocess.run(command,cwd=args.sandbox,env=env,capture_output=True,text=True,timeout=60)
finally:server.shutdown();server.server_close()
print('exit',result.returncode,'requests',len(requests),'stdout',result.stdout[-1200:],'stderr',result.stderr[-1000:])
assert result.returncode==0 and len(requests)==3 and 'Completed.' in result.stdout
assert all(x['seed']==3 and x['chat_template_kwargs']['enable_thinking'] is False for x in requests)
expected=private/'expected.md';shutil.copyfile(root/task['fixture'],expected)
subprocess.run([plan['binary'],'table-add-row',str(expected),'--args',json.dumps({'table':{'heading':'Components'},'position':'end','values':['sprocket','active','rowan']}),'--json'],check=True,capture_output=True)
assert fixture.read_bytes()==expected.read_bytes()
record={'model_requests':0,'fake_provider_requests':3,'actual_cli_exit_code':result.returncode,'correct_final_document':True,'real_read_after_bound_action':True,'only_read_available_after_success':True,'provider_settings_verified':True,'tool_allowlist':flags[5],'command_flags':flags,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'stdout':result.stdout,'stderr':result.stderr,'provider_requests':requests}
out=root/'bench/results/sensenova_loop_9b_q8_release_cli_v2_cpu_20261130.json';assert not out.exists();out.write_text(json.dumps(record,indent=2)+'\n');print('Saved',out)
