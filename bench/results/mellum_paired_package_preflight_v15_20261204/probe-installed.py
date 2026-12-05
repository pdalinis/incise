from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import datetime,hashlib,json,os,shutil,subprocess,sys,tempfile,threading
sys.path.insert(0,'bench')
import mellum_kb_pi_v5 as controller
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();plan=json.loads(Path('bench/mellum_pi_kb_independent3_v18_20261204_plan.json').read_text());case=next(c for c in json.loads(Path(plan['cases']).read_text())['cases'] if c['id']=='present-prerequisite');condition_case=case;row_case=next(c for c in json.loads(Path('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json').read_text())['cases'] if c['id']=='material-add')
insertion_case=next(c for c in json.loads(Path('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json').read_text())['cases'] if c['id']=='ordered-between')
studio_cases={c['id']:c for c in json.loads(Path('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json').read_text())['cases']}
extra_cases={'parent-first-child':('experiment-child','section_insert_target'),'repeated-clarification':('ambiguous-log','section_clarification_target'),'ordered-removal':('ordered-remove','list_remove_target'),'named-subtree-promotion':('validation-promote','section_set_level_target'),'typed-key-preservation':('metadata-nested','frontmatter_set_boolean')}
entry_case=next(c for c in json.loads(Path('bench/synthetic/mellum-kb-independent5-v1-20261204/cases.json').read_text())['cases'] if c['id']=='equipment-pipe')
nested_case=next(c for c in json.loads(Path('bench/synthetic/mellum-kb-independent6-v1-20261204/cases.json').read_text())['cases'] if c['id']=='routine-complete')
installation=json.loads(Path('bench/results/mellum_paired_package_preflight_v15_20261204/pi-package-proof.json').read_text());plan['pi_sdk']=installation['installed_sdk'];plan['binary']=installation['resolver']['selected']['path'];plan['binary_sha256']=installation['resolver']['sha256']
out=Path('bench/results/mellum_paired_package_preflight_v15_20261204/installed-normal-sdk');out.mkdir();work=Path(tempfile.mkdtemp(prefix='incise-pi-normal-condition-',dir='/private/tmp'));(work/'extension').mkdir();shutil.copyfile(Path(installation['installed_package'])/'package.json',work/'package.json')
entry=work/'extension/entry.ts';entry.write_text('import incise from '+json.dumps(str(Path(installation['installed_package'])/'extension/index.ts'))+';\nimport readGuard from '+json.dumps(str(root/'bench/sensenova_read_guard.mjs'))+';\nexport default async function(pi) { await incise(pi); await readGuard(pi); }\n')
wrapper=work/'incise';shutil.copyfile(root/plan['cli_observer'],wrapper);wrapper.chmod(0o755)
tools=list(dict.fromkeys(controller.base.host.ALL_TOOLS+['list_append_target','section_delete_target','table_add_row_target','table_delete_row_target','table_update_cell_target','read','edit','write','list_readback_target','condition_result_target','approval_request_target','section_clarification_target','list_inspection_target','frontmatter_set']))
assert not plan.get('action_tools')
state={};requests=[]
class Provider(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])));i=state['requests'];state['requests']+=1
  requests.append({'sample':state['name'],'index':i,'payload':payload})
  active=[t['function']['name'] for t in payload.get('tools',[])];choice=payload.get('tool_choice');forced=choice.get('function',{}).get('name') if isinstance(choice,dict) else None
  if forced:
   name,args=forced,{}
  elif state.get('preferred') in active:
   name,args=state['preferred'],{}
  elif 'table_add_row_target' in active:
   name,args='table_add_row_target',{}
  elif 'list_append_target' in active:
   name,args='list_append_target',{}
  elif 'condition_result_target' in active:
   name,args='condition_result_target',{}
  elif i==0:
   name,args='md_outline',{'path':case['fixture']}
  elif i==1:
   name,args='section_edit',{'path':case['fixture'],'action':'append','section':{'heading':'Harbor notebook > Projects > Tern'},'text':'Inspection booked.'}
  else:name,args=None,None
  message={'role':'assistant','content':None,'tool_calls':[{'index':0,'id':f'scripted-{i}','type':'function','function':{'name':name,'arguments':json.dumps(args)}}]} if name else {'role':'assistant','content':'Scripted endpoint; not a model accuracy result.'}
  envelope={'id':'cpu-only','object':'chat.completion.chunk','created':0,'model':plan['model_definition']['id'],'choices':[{'index':0,'delta':message,'finish_reason':'tool_calls' if name else 'stop'}]}
  body=('data: '+json.dumps(envelope)+'\n\ndata: [DONE]\n\n').encode();self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start();results=[]
try:
 for name,instruction,case in [
  ('global-positive-control','If a heading named "Tern" exists, append "Inspection booked." to it. Otherwise leave the file unchanged.',condition_case),
  ('direct-child',condition_case['instruction'],condition_case),
  ('scoped-false-condition',condition_case['instruction'].replace('Tern','Gannet'),condition_case),
  ('ordered-row','Add this material entry at the end of Materials: Cotton tape, 4 spools, Shelf B, Noor.',row_case),
  ('two-anchor-insertion',insertion_case['instruction'],insertion_case),
  *[(name,studio_cases[task]['instruction'],studio_cases[task]) for name,(task,tool) in extra_cases.items()],
  ('entry-labelled-cell',entry_case['instruction'],entry_case),
  ('parent-state',nested_case['instruction'],nested_case)
 ]:
  project=work/name;file=project/case['fixture'];file.parent.mkdir(parents=True);shutil.copyfile(root/case['fixture'],file);before=file.read_bytes();state.update(name=name,requests=0,preferred={'entry-labelled-cell':'table_update_cell_target','parent-state':'list_set_checked_target'}.get(name,extra_cases.get(name,(None,None))[1]))
  env=dict(os.environ,INCISE_BIN=str(wrapper),INCISE_PROFILE=plan['profile'],MELLUM_REAL_INCISE=plan['binary'],MELLUM_CLI_TRACE=str((out/(name+'-cli.jsonl')).resolve()),MELLUM_BINARY_SHA256=plan['binary_sha256'],MELLUM_ALLOWED_FILE=str(file),SENSENOVA_ALLOWED_READ=str(file));env.pop('INCISE_MODEL_FAMILY',None)
  request={'mode':'run','cwd':str(project),'agentDir':str(project/'.agent'),'extension':str(entry),'piSdk':plan['pi_sdk'],'endpoint':f'http://127.0.0.1:{server.server_port}/v1','tools':tools,'model':plan['model_definition'],'thinkingLevel':'off','seed':2,'maxTurns':10,'prompt':f"In `{case['fixture']}`: {instruction}",'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True}
  process=subprocess.run(['node',str(root/plan['worker'])],input=json.dumps(request),capture_output=True,text=True,env=env,timeout=120)
  (out/(name+'-stdout.log')).write_text(process.stdout);(out/(name+'-stderr.log')).write_text(process.stderr);assert process.returncode==0,process.stderr
  lines=[s for s in process.stdout.splitlines() if s.startswith('PI_BENCH_RESULT=')];assert len(lines)==1;result=json.loads(lines[0].split('=',1)[1]);result.update(sample=name,initial_sha256=hashlib.sha256(before).hexdigest(),final_sha256=sha(file),final_document=file.read_text(),scope='Scripted normal SDK prompt flow; zero actual model calls, not accuracy data.');results.append(result)
  (out/(name+'-result.json')).write_text(json.dumps(result,indent=2)+'\n')
finally:server.shutdown()
(out/'mock-requests.json').write_text(json.dumps(requests,indent=2)+'\n');(out/'probe.py').write_text(Path(__file__).read_text())
assert results[0]['final_sha256']==condition_case['expected_sha256'],'Positive control must perform exact oracle edit'
assert results[1]['final_sha256']==condition_case['expected_sha256'],'Private candidate must perform exact oracle edit through normal hooks'
assert results[2]['initial_sha256']==results[2]['final_sha256'],'Scoped false condition must preserve every byte'
assert results[3]['final_sha256']==row_case['expected_sha256'],'Installed prepared row must keep all four cells distinct'
assert results[4]['final_sha256']==insertion_case['expected_sha256'],'Installed insertion must retain exact ordered numbering'
assert results[-1]['final_sha256']==nested_case['expected_sha256'],'Installed parent state changes only existing marker'
assert results[-2]['final_sha256']==entry_case['expected_sha256'],'Installed entry-labelled cell must preserve literal label and other bytes'
for result in results[5:-2]:
 task=extra_cases[result['sample']][0];assert result['final_sha256']==studio_cases[task]['expected_sha256'],result['sample']
freeze=json.loads(Path('bench/results/mellum_studio_regression_freeze_v16_20261204.json').read_text());assert all(sha(p)==h for p,h in freeze['source_union_sha256'].items())
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Actual installed Pi SDK normal session.prompt path with local scripted-only provider. No real model requests; root product sources unchanged; actual installed main/native version2 package files are byte-verified against the current private matching-version source. Existing ideal() preflight calls tool definitions directly without session.prompt; it does not cover before_agent_start policy resolution.','source_freeze_inputs_unchanged':len(freeze['source_union_sha256']),'sdk':plan['pi_sdk'],'worker':plan['worker'],'worker_sha256':sha(plan['worker']),'positive_global_condition_exact_edit':True,'direct_child_condition_exact_edit':True,'scoped_false_condition_unchanged':True,'case':condition_case,'ordered_row_case':row_case,'ordered_row_exact_four_cells':True,'entry_labelled_cell_exact':True,'parent_state_exact':True,'two_anchor_insertion_exact':True,'additional_cases':{name:studio_cases[task] for name,(task,tool) in extra_cases.items()},'samples':[{'name':r['sample'],'initial_sha256':r['initial_sha256'],'final_sha256':r['final_sha256'],'final_content':r.get('final_content'),'tools':[(t['name'],t.get('is_error')) for t in r.get('tool_results',[])]} for r in results],'actual_model_calls':0,'candidate_gate':False,'next_step':'Installed-package compatibility evidence only. Full/fresh actual model qualification,final docs/version availability,platform CI and publication remain required.'}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
