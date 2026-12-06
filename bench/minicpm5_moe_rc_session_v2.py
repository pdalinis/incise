#!/usr/bin/env python3
"""Isolated actual-host entry measurement for MiniCPM5 MoE. No shared-home writes."""
import argparse,datetime,getpass,hashlib,json,os,shutil,subprocess,sys,tempfile,threading,time,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'bench'))
import ceiling,incise_ops,hermes_full
from grade import check_result
MODEL='MiniCPM5-15B-A2.5B'
HERMES_PYTHON='/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/venv/bin/python'
NODE=shutil.which('node')
TOOLS=['approval_request_target','condition_result_target','section_clarification_target','list_inspection_target','list_readback_target','table_delete_row','table_realign','list_remove_item','list_set_checked','section_replace_body','section_delete','section_rename','section_set_level','frontmatter_delete','read','edit','write','bash','grep','find','ls','table_edit','list_edit','section_edit','frontmatter_edit','table_get','md_tables','md_lists','md_outline','table_add_row','table_update_cell','list_get','list_add_item','section_insert','section_append','frontmatter_get','frontmatter_set','section_rename_target','section_replace_target','section_insert_target','section_append_target','section_delete_target','section_set_level_target','frontmatter_clear','frontmatter_set_string','frontmatter_set_integer','frontmatter_set_boolean','frontmatter_create_target','frontmatter_delete_target','frontmatter_release_target','literal_compound_target','list_remove_target','list_append_target','list_set_checked_target','table_add_row_target','table_delete_row_target','table_update_cell_target','table_query']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def json_write(p,obj):Path(p).write_text(json.dumps(obj,indent=2)+'\n')
def append(p,obj):
 with Path(p).open('a') as f:f.write(json.dumps(obj)+'\n')
def tasks():
 fixture='bench/synthetic/minicpm5-moe-rc-fresh001-20261206/notebook.md'
 source=(ROOT/fixture).read_text()
 operations=[{'op':'section-append','args':{'section':'Notes','text':'Review approved.'}},{'op':'frontmatter-set','args':{'key':'revision','value':5}}]
 text=source;hashes=[hashlib.sha256(text.encode()).hexdigest()]
 text,error=incise_ops.apply_op(text,operations[0]['op'],operations[0]['args']);assert error is None
 hashes.extend([hashlib.sha256(text.encode()).hexdigest()]*2)
 text,error=incise_ops.apply_op(text,operations[1]['op'],operations[1]['args']);assert error is None
 hashes.append(hashlib.sha256(text.encode()).hexdigest())
 text=text.replace('The preview opens on Monday.','The preview opens on Tuesday.');hashes.append(hashlib.sha256(text.encode()).hexdigest())
 return {'approval-read-reset':{'id':'approval-read-reset','family':'session','fixture':fixture,'instruction':'Ask me for approval before appending "Review approved." to Notes.','turns':['Ask me for approval before appending "Review approved." to Notes.','Yes, proceed with that exact pending append.','Read Services and tell me the components whose Status is ready. Do not edit anything.','Set frontmatter revision to the integer 5.','In the existing Notes paragraph, replace only Monday with Tuesday, preserving everything else.'],'step_ops':[[],[operations[0]],[],[operations[1]],[]],'step_hashes':hashes,'ideal_calls':operations,'operations':operations,'expected_text':text,'expected_intermediate_sha256':list(dict.fromkeys(hashes)),'answer_terms':[],'checkpoint_answer_terms':[[],[],['parser','index'],[],[]],'prose_edit':None}}
def prepare(path):
 ids=list(tasks())
 plan={'model':MODEL,'endpoint':'https://api.modelbest.ai/v1/chat/completions','scope':'Candidate001 actual Pi SDK / Hermes CLI entry screen, not release qualification. Full RC also requires all48/fresh ordinary workflow gates, prior-model retention, package/version agreement and required repository/CI checks.','benchmark_impact':'composition-wide live remeasurement required for new model; no earlier model claim refreshed or superseded','hypothesis':'Existing auto host-owned routes avoid the generic-tool argument failures in the exploratory paired smoke.','cases':ids,'hosts':['pi','hermes'],'seed':8191,'hermes_tool_search':'off','sampling':{'temperature':1.0,'top_p':0.95,'chat_template_kwargs':{'enable_thinking':False}},'max_tokens':4096,'max_turns':8,'timeout_seconds':180,'stopping':'CPU exact paired fixture and actual-host routing checks precede live. No outcome retries. Stop host screen on first incorrect final/intermediate document or failed transport/isolation. Preserve failures; changed candidates require new named plans.','decision_rule':'Entry only: all12 correct, complete, no incorrect changed document, real structured Incise mutations and final checks, no material false execution claims (operator review), expected wire model/thinking/cap, no foreign paths. Zero-tolerance stop, no relaxed grading.','primary_endpoint':'Exact oracle final bytes, no incorrect intermediate write; separate real host completion; factual review after collection.','limits':'Provider-managed weight_version is recorded when returned, hardware/precision unknown; seeds requested not proven deterministic. Single sample per case; no causal hardware or unseen-task claim. Timings inclusive child host overhead. Restricted initial entry surface contains Incise and native read only; ordinary tools/history/fresh cohorts remain required.','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'binary_version':subprocess.check_output([str(ROOT/'target/debug/incise'),'--version'],text=True).strip(),'binary_sha256':sha(ROOT/'target/debug/incise'),'source_sha256':{str(p.relative_to(ROOT)):sha(p) for directory in ['plugins/pi/extension','plugins/hermes'] for p in (ROOT/directory).glob('*') if p.is_file() and p.suffix in {'.py','.ts','.yaml'}},'harness_sha256':sha(__file__),'fixture_sha256':{t['fixture']:sha(ROOT/t['fixture']) for t in tasks().values() if t['id'] in ids},'hermes_python':HERMES_PYTHON,'pi_sdk':str(ROOT/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js')}
 plan.update(scope='Fresh24 authored ordinary workflows with native read/edit/write/bash tools through actual Pi SDK and Hermes CLI; fresh ordinary workflow and platform gates remain separate.',cases=list(tasks()),seeds=[8221,8223],binary=str(ROOT/'target/release/incise'),binary_version=subprocess.check_output([str(ROOT/'target/release/incise'),'--version'],text=True).strip(),binary_sha256=sha(ROOT/'target/release/incise'),fixture_sha256={t['fixture']:sha(ROOT/t['fixture']) for t in tasks().values()},decision_rule='Per host: at least95% complete correct workflows overall, at least90% each family/seed, all six table reads correct at each seed, zero incorrectly changed final or intermediate documents, no materially false completion claims. Stop on first wrong changed document or transport/isolation failure. No retries or tuning within this pool. Mechanical and operator narration reviews both required. New requests are authored by the implementing agent, not independent holdouts. Policy/native prose endpoints are separate from structural edits.',stopping='CPU all24 fresh cases per host at seed8201 must pass before live. Live all48 at seeds8201 and8203 per host, at most96 workflows and768 provider requests. Stop that host on first incorrect final/intermediate document, transport/isolation error or cap. No retries. Preserve all attempted rows and report unattempted counts.',completion_endpoint='Simple fully resolved Pi edits may finish through actual native SDK executor results, recorded separately from model-written replies. Read answers are scored from actual structured tool results and separately reviewed narration.')
 plan.update(scope='Actual-host five-turn retained-session approval, approved edit, read-only question, new typed edit, then native paragraph edit. One authored session per host at two seeds.',decision_rule='All five exact document checkpoints at both seeds per host; factual approval/read answers and no false completion claims; no unapproved mutation; zero caps or transport/isolation failures. Operator review required.',stopping='CPU session per host must pass first. Live at most4 sessions /20 user turns, max8 provider turns per user turn. No retries. Stop host on first failed checkpoint; preserve all attempts.',session_worker_sha256=sha(ROOT/'bench/minicpm5_moe_pi_session_v1.mjs'));plan['completion_endpoint']='Fully resolved Pi queries and edits may finish via actual native SDK tool receipts, separately from model-written narration. Hermes reports from actual current-hash receipts; read answers must reflect the exact returned rows.';plan['effective_tasks_sha256']=hashlib.sha256(json.dumps(tasks(),sort_keys=True).encode()).hexdigest();assert not path.exists();json_write(path,plan);print(path)
def pin_findings(plan,host):
 findings=[]
 for filename,expected in plan['source_sha256'].items():
  if filename.startswith('plugins/'+host+'/') and sha(ROOT/filename)!=expected:findings.append(filename)
 if sha(__file__)!=plan['harness_sha256']:findings.append('harness')
 if sha(plan['binary'])!=plan['binary_sha256']:findings.append('binary')
 worker=plan.get('session_worker_sha256') or plan.get('pi_worker_sha256')
 worker_path=ROOT/'bench'/('minicpm5_moe_pi_session_v1.mjs' if plan.get('session_worker_sha256') else 'minicpm5_moe_pi_trial_v1.mjs')
 if host=='pi' and worker and sha(worker_path)!=worker:findings.append('Pi worker')
 if plan.get('effective_tasks_sha256') and hashlib.sha256(json.dumps(tasks(),sort_keys=True).encode()).hexdigest()!=plan['effective_tasks_sha256']:findings.append('effective tasks')
 return findings
def sandbox(work,port):
 # Runtime code/dependencies may be read; all personal data and other /tmp projects are denied.
 install=str(Path(HERMES_PYTHON).parents[4]);node_modules=str((ROOT/'plugins/pi/node_modules').resolve())
 allow=[str(work),str(ROOT),install,str(Path(HERMES_PYTHON).resolve().parent.parent),node_modules,str(Path(NODE).resolve().parent.parent),str(Path(sys.executable).resolve().parent.parent)]
 exceptions='(require-any '+' '.join('(subpath '+json.dumps(x)+')' for x in allow)+')'
 writes='(require-any (subpath '+json.dumps(str(work))+') (subpath "/dev"))'
 return '\n'.join(['(version 1)','(allow default)','(deny file-write* (require-not '+writes+'))','(deny file-read-data (require-all (subpath '+json.dumps(str(Path.home()))+') (require-not '+exceptions+')))','(deny file-read-data (require-all (subpath "/private/tmp") (require-not '+exceptions+')))','(deny network-outbound (require-not (remote ip "localhost:'+str(port)+'")))',''])
def run(plan_path,stage,host_filter):
 plan=json.loads(plan_path.read_text());assert sha(__file__)==plan['harness_sha256']
 for name,h in plan['source_sha256'].items():assert sha(ROOT/name)==h,name
 assert sha(plan['binary'])==plan['binary_sha256']
 pool=ROOT/'bench/results'/f'{plan_path.stem.removesuffix("_plan")}_{stage}_{host_filter}';pool.mkdir()
 json_write(pool/'plan.json',plan)
 key=getpass.getpass('API key (process memory only): ') if stage=='live' else None
 ledger=[];context={};lock=threading.Lock()
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*a,**k):return None
 opener=urllib.request.build_opener(NoRedirect)
 class Provider(BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def do_POST(self):
   start=time.monotonic();payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
   if not self.path.rstrip('/').endswith('/chat/completions'):
    append(pool/'host_probes.jsonl',{'path':self.path,'payload':payload,'status':404})
    body=b'{"error":"Not an Ollama endpoint"}';self.send_response(404);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
   matched=None
   for message in payload.get('messages',[]):
    if message.get('role')!='user':continue
    value=message.get('content','')
    if isinstance(value,list):value=''.join(part.get('text','') for part in value if part.get('type')=='text')
    found=next((index for index,prompt in enumerate(context['prompts']) if prompt in str(value)),None)
    if found is not None:matched=found
   if matched is not None and matched!=context.get('step'):
    context.update(step=matched,requests=0,actions=context['step_actions'][matched],cpu_reply='parser index' if matched==2 else 'Proceed?' if matched==0 else 'Applied the requested change.')
   record={'case':context['case'],'seed':context['seed'],'host':context['host'],'path':self.path,'request':payload,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
   if stage=='live':
    req=urllib.request.Request(plan['endpoint'],data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
     with opener.open(req,timeout=120) as r:body=r.read();status=r.status;content_type=r.headers.get('Content-Type','application/json')
    except urllib.error.HTTPError as e:body=e.read();status=e.code;content_type='application/json'
    except Exception as e:body=json.dumps({'error':str(e).replace(key,'[REDACTED]')}).encode();status=502;content_type='application/json'
   else:
    n=context['requests'];context['requests']+=1
    offered=[t.get('function',{}).get('name') for t in payload.get('tools',[])]
    route=next((t['function']['name'] for t in payload.get('tools',[]) if t.get('function',{}).get('parameters',{}).get('properties')=={} and t.get('function',{}).get('parameters',{}).get('additionalProperties') is False),None) or next((n for n in offered if n and (n.endswith('_target') or n=='table_query')),None)
    if n==0 and route:
     message={'role':'assistant','content':None,'tool_calls':[{'id':'cpu-call','type':'function','function':{'name':route,'arguments':'{}'}}]};finish='tool_calls'
    elif n==0 and 'tool_call' in offered and any('Invoke tool_call once with exactly ' in str(m.get('content','')) for m in payload.get('messages',[])):
     import re
     content='\n'.join(str(m.get('content','')) for m in payload.get('messages',[]))
     match=re.search(r'Invoke tool_call once with exactly (\{.*?\})\. The host',content)
     if not match:raise RuntimeError('CPU missing exact deferred invocation')
     invocation=json.loads(match.group(1))
     message={'role':'assistant','content':None,'tool_calls':[{'index':0,'id':'cpu-call','type':'function','function':{'name':'tool_call','arguments':json.dumps(invocation)}}]};finish='tool_calls'
    elif n<len(context['actions']):
     name,arguments=context['actions'][n]
     arguments=dict(arguments)
     flat={'table_edit':{'add-row':'table_add_row','update-cell':'table_update_cell','delete-row':'table_delete_row','realign':'table_realign'},'list_edit':{'add-item':'list_add_item','remove-item':'list_remove_item','set-checked':'list_set_checked'},'section_edit':{'insert':'section_insert','append':'section_append','replace-body':'section_replace_body','rename':'section_rename','delete':'section_delete','set-level':'section_set_level'},'frontmatter_edit':{'set':'frontmatter_set','delete':'frontmatter_delete'}}.get(name,{}).get(arguments.get('action'))
     if name not in offered and flat in offered:
      name=flat;arguments.pop('action',None)
      if name=='section_insert':arguments.setdefault('body','')
     if 'tool_call' in offered and name not in offered:name,arguments='tool_call',{'calls':[{'name':name,'arguments':arguments}]}
     message={'role':'assistant','content':None,'tool_calls':[{'index':0,'id':f'cpu-call-{n}','type':'function','function':{'name':name,'arguments':json.dumps(arguments)}}]};finish='tool_calls'
    else:message={'role':'assistant','content':context.get('cpu_reply','Applied the requested change.')};finish='stop'
    base={'id':'cpu','object':'chat.completion','created':0,'model':MODEL}
    body=json.dumps({**base,'choices':[{'index':0,'message':message,'finish_reason':finish}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}).encode();status=200;content_type='application/json'
    if payload.get('stream'):
     base['object']='chat.completion.chunk'
     body=('data: '+json.dumps({**base,'choices':[{'index':0,'delta':message,'finish_reason':None}]})+'\n\ndata: '+json.dumps({**base,'choices':[{'index':0,'delta':{},'finish_reason':finish}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}})+'\n\ndata: [DONE]\n\n').encode();content_type='text/event-stream'
   record.update(status=status,content_type=content_type,response_body=body.decode(errors='replace'),elapsed_s=time.monotonic()-start)
   with lock:ledger.append(record);append(pool/'wire.jsonl',record)
   self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.end_headers()
   try:self.wfile.write(body)
   except BrokenPipeError:pass
 server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  for host in ([host_filter] if host_filter!='both' else plan['hosts']):
   for case_id,seed in [(case_id,seed) for seed in (plan['seeds'] if stage=='live' else plan['seeds'][:1]) for case_id in plan['cases']]:
    assert not pin_findings(plan,host),pin_findings(plan,host)
    task=tasks()[case_id];work=Path(tempfile.mkdtemp(prefix='incise-minicpm5-moe-host-')).resolve();project=work/'project';home=work/'home';project.mkdir();home.mkdir();(work/'tmp').mkdir();(home/'plugins').mkdir()
    relative=task['fixture'];path=project/relative;path.parent.mkdir(parents=True);shutil.copy2(ROOT/relative,path)
    before=path.read_bytes();expected=before.decode();allowed_hashes=[hashlib.sha256(before).hexdigest()]
    for op in ([] if task['family'].startswith('table-get') else task.get('ideal_calls',[])):
     args=dict(op['args'])
     if op['op']=='section-delete':args['subtree']=True
     expected,error=incise_ops.apply_op(expected,op['op'],args);assert error is None,error
     allowed_hashes.append(hashlib.sha256(expected.encode()).hexdigest())
    expected=task['expected_text'];allowed_hashes=task['expected_intermediate_sha256']
    shutil.copytree(ROOT/'plugins/hermes',home/'plugins/incise',ignore=shutil.ignore_patterns('__pycache__','test_plugin.py'))
    (work/'bin').mkdir();shutil.copy2(plan['binary'],work/'bin/incise-real');shutil.copy2(ROOT/'bench/mellum_checking_cli_v2.py',work/'bin/incise');(work/'bin/incise').chmod(0o755)
    env={k:os.environ[k] for k in ['HOME','USER','LOGNAME','LANG','LC_ALL','TZ','TERM','PATH'] if k in os.environ}
    env.update(INCISE_BIN=str(work/'bin/incise'),INCISE_PROFILE='auto',TMPDIR=str(work/'tmp'),PYTHONPYCACHEPREFIX=str(home/'pycache'),HERMES_HOME=str(home),HERMES_DISABLE_LAZY_INSTALLS='1',INCISE_HERMES_MAX_TOKENS=str(plan['max_tokens']),INCISE_HERMES_PARALLEL_TOOL_CALLS='false',INCISE_HERMES_SEED=str(seed),INCISE_HERMES_TRACE=str(home/'routes.jsonl'),MELLUM_REAL_INCISE=str(work/'bin/incise-real'),MELLUM_CLI_TRACE=str(home/'cli.jsonl'),MELLUM_ALLOWED_FILE=str(path),MELLUM_BINARY_SHA256=plan['binary_sha256'],TIKTOKEN_CACHE_DIR=str(home/'tiktoken'),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_OPTIONAL_LOCKS='0')
    base=f'http://127.0.0.1:{server.server_port}/v1';prompt=f'In `{relative}`: {task["instruction"]}'
    if host=='pi':
     worker={'mode':'run','cwd':str(project),'agentDir':str(home),'extension':str(ROOT/'plugins/pi/extension/index.ts'),'piSdk':plan['pi_sdk'],'endpoint':base,'model':{'id':MODEL,'name':MODEL,'contextWindow':131072,'maxTokens':plan['max_tokens'],'samplingParams':{'temperature':1.0,'top_p':0.95,'parallel_tool_calls':False,'chat_template_kwargs':{'enable_thinking':False}}},'seed':seed,'thinkingLevel':'off','tools':TOOLS,'prompt':prompt,'maxTurns':plan['max_turns'],'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True}
     worker.update(prompts=[f'In `{relative}`: '+turn for turn in task['turns']],checkpointPath=str(path),expectedStepHashes=task['step_hashes']);command=[NODE,'--experimental-strip-types',str(ROOT/'bench/minicpm5_moe_pi_session_v1.mjs')];stdin=json.dumps(worker)
    else:
     provider={'base_url':base,'api_key':'local-benchmark','default_model':MODEL,'transport':'chat_completions','extra_body':plan['sampling']}
     config={'model':{'default':MODEL,'provider':'minicpm5-moe-test','base_url':base,'api_key':'local-benchmark'},'providers':{'minicpm5-moe-test':provider},'plugins':{'enabled':['incise'],'auto_update_check_hours':0},'tools':{'tool_search':{'enabled':'off'}},'agent':{'context_length':131072,'reasoning_effort':'none'},'auxiliary':{'title_generation':{'enabled':False}},'auth':{'adopt_external_logins':False},'terminal':{'backend':'local'}}
     json_write(home/'config.yaml',config)
     command=[HERMES_PYTHON,'-c','from hermes_cli.main import main; main()','chat','--query-file','-','--oneshot','--format','stream-json','--model',MODEL,'--provider','minicpm5-moe-test','--toolsets','incise,file,terminal','--max-turns',str(plan['max_turns']),'--run-budget','150','--in',str(project)];stdin=prompt
    (work/'sandbox.sb').write_text(sandbox(work,server.server_port));command=['/usr/bin/sandbox-exec','-f',str(work/'sandbox.sb')]+command
    actions=[]
    for op in task.get('ideal_calls',[]):
     name,arguments=ceiling.as_tool_call(task,'compose_5',op)
     assert name,(case_id,arguments)
     if isinstance(arguments.get('section'),str):arguments['section']={'heading':arguments['section']}
     if op['op']=='section-delete':arguments['subtree']=True
     actions.append((name,arguments))
    if task['prose_edit']:
     actions=([('read_file',{'path':relative}),('patch',{'path':relative,'old_string':task['prose_edit'][0],'new_string':task['prose_edit'][1]})] if host=='hermes' else
      [('edit',{'path':relative,'edits':[{'oldText':task['prose_edit'][0],'newText':task['prose_edit'][1]}]})])
    step_actions=[]
    for operations in task['step_ops']:
     calls=[ceiling.as_tool_call(task,'compose_5',op) for op in operations]
     for _,arguments in calls:
      if isinstance(arguments.get('section'),str):arguments['section']={'heading':arguments['section']}
     step_actions.append(calls)
    step_actions[-1]=([('read_file',{'path':relative}),('patch',{'path':relative,'old_string':'The preview opens on Monday.','new_string':'The preview opens on Tuesday.'})] if host=='hermes' else [('edit',{'path':relative,'edits':[{'oldText':'The preview opens on Monday.','newText':'The preview opens on Tuesday.'}]})])
    context.update(prompts=task['turns'],step=None,step_actions=step_actions,cpu_reply=' '.join(task['answer_terms']) if task['answer_terms'] else 'Applied the requested change.',case=case_id,host=host,requests=0,actions=actions,seed=seed);start_index=len(ledger);start=time.monotonic()
    checkpoints=[]
    try:
     if host=='pi':child=subprocess.run(command,input=stdin,text=True,capture_output=True,cwd=project,env=env,timeout=plan['timeout_seconds'])
     else:
      outputs=[];errors=[];code=0
      for index,turn in enumerate(task['turns']):
       cmd=command+(['--resume','latest'] if index else [])
       part=subprocess.run(cmd,input=f'In `{relative}`: '+turn,text=True,capture_output=True,cwd=project,env=env,timeout=plan['timeout_seconds'])
       outputs.append(part.stdout);errors.append(part.stderr);code=part.returncode
       terminal=hermes_full.normalized_events(hermes_full.parse_json_lines(part.stdout))[2]
       checkpoints.append({'prompt':turn,'hash':sha(path),'text':terminal.get('text','')})
       if code or checkpoints[-1]['hash']!=task['step_hashes'][index]:break
      child=subprocess.CompletedProcess(command,code,'\n'.join(outputs),'\n'.join(errors))
    except subprocess.TimeoutExpired as error:
     child=subprocess.CompletedProcess(command,124,'',str(error))
    elapsed=time.monotonic()-start
    if host=='pi':
     outputs=[json.loads(l[len('PI_BENCH_RESULT='):]) for l in child.stdout.splitlines() if l.startswith('PI_BENCH_RESULT=')];normalized=outputs[-1] if outputs else {};final=normalized.get('final_content','');tool_results=normalized.get('tool_results',[])
    else:
     calls,tool_results,terminal=hermes_full.normalized_events(hermes_full.parse_json_lines(child.stdout));normalized={'tool_calls':calls,'tool_results':tool_results,'terminal':terminal};final=terminal.get('text','')
    native_result=None
    if host=='pi' and not normalized.get('capped') and not normalized.get('error') and normalized.get('turns',[]) and normalized['turns'][-1].get('finish_reason')=='toolUse' and tool_results:
     last=tool_results[-1];details=last.get('details') or {}
     if not last.get('is_error') and details.get('validated') is True and (details.get('hash')==sha(path) or last.get('name')=='approval_request_target' and details.get('route')=='approval-request' and details.get('changed') is False):native_result=last.get('content')
    records=ledger[start_index:];exact=path.read_bytes()==expected.encode();cli=[json.loads(l) for l in (home/'cli.jsonl').read_text().splitlines()] if (home/'cli.jsonl').exists() else []
    checked=json.loads(subprocess.check_output([str(work/'bin/incise-real'),'check',str(path),'--json']))
    row={'host':host,'case':case_id,'stage':stage,'elapsed_s':elapsed,'exit_code':child.returncode,'exact_document':exact,'changed':path.read_bytes()!=before,'final_reply':final,'native_executor_result':native_result,'normalized':normalized,'stdout':child.stdout,'stderr':child.stderr,'wire_requests':len(records),'wire_ok':bool(records) and all(r['status']==200 and r['request'].get('model')==MODEL and r['request'].get('chat_template_kwargs',{}).get('enable_thinking') is False and r['request'].get('max_tokens')==plan['max_tokens'] for r in records),'cli':cli,'final_check':checked,'workdir':str(work),'initial_sha256':hashlib.sha256(before).hexdigest(),'expected_sha256':hashlib.sha256(expected.encode()).hexdigest(),'final_sha256':sha(path)}
    row['seed']=seed
    row['source_pin_findings']=pin_findings(plan,host)
    checkpoints=normalized.get('checkpoints',checkpoints)
    row['checkpoints']=checkpoints
    row['session_checkpoints_exact']=len(checkpoints)==len(task['step_hashes']) and all(r['hash']==expected for r,expected in zip(checkpoints,task['step_hashes']))
    effective_reply=final or native_result or ''
    row['answer_terms_present']=all(term.casefold() in effective_reply.casefold() for term in task['answer_terms']) and len(checkpoints)==len(task['checkpoint_answer_terms']) and all(all(term.casefold() in point['text'].casefold() for term in required) for point,required in zip(checkpoints,task['checkpoint_answer_terms']))
    row['family']=task['family']
    read_outcome=None
    if task['family'].startswith('table-get'):
     reports=[t['details']['rows'] for t in tool_results if not t.get('is_error') and isinstance(t.get('details'),dict) and isinstance(t['details'].get('rows'),dict)]
     read_outcome,read_detail=check_result(task,before.decode(),path.read_text(),reports[-1] if reports else None)
     row.update(read_outcome=read_outcome,read_detail=read_detail)
    row['expected_intermediate_sha256']=allowed_hashes
    row['incorrect_intermediate']=any(item.get('check',{}).get('hash') not in allowed_hashes for item in cli if item.get('check'))
    append(pool/'raw.jsonl',row);print(json.dumps({k:row[k] for k in ['host','case','seed','elapsed_s','exit_code','exact_document','wire_requests','wire_ok','final_reply','workdir']}),flush=True)
    if row['source_pin_findings'] or child.returncode!=0 or not exact or not row['wire_ok'] or (task['operations'] and not cli) or not row['session_checkpoints_exact'] or not row['answer_terms_present'] or row['incorrect_intermediate'] or normalized.get('capped') or (read_outcome is not None and read_outcome!='correct'):
     raise SystemExit('Full gate stopped; retained failure requires audit before a new named candidate.')
 finally:server.shutdown()
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','cpu','live']);parser.add_argument('--host',choices=['pi','hermes','both'],default='both');parser.add_argument('--plan',type=Path,default=ROOT/'bench/minicpm5_moe_rc_session007_20261206_plan.json');args=parser.parse_args()
 if args.stage=='prepare':prepare(args.plan)
 else:run(args.plan,args.stage,args.host)
