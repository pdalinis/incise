import hashlib,importlib.util,json,os,subprocess,sys,tempfile,shutil
from pathlib import Path
root=Path.cwd();sys.path.insert(0,str(root/'bench'));import pi_composition as tasks
os.environ['INCISE_BIN']='/private/tmp/incise-080-github-release-check/incise'
for key in ['INCISE_MODEL_FAMILY','INCISE_HERMES_MAX_TOKENS','INCISE_HERMES_SEED','INCISE_HERMES_PARALLEL_TOOL_CALLS']:os.environ.pop(key,None)
snapshot=Path(tempfile.mkdtemp(prefix='incise-hermes-bridge-reach-'));shutil.copytree(root/'plugins/hermes',snapshot/'baseline');(snapshot/'baseline/safe_routed.py').write_bytes(subprocess.check_output(['git','show','v0.8.0:plugins/hermes/safe_routed.py']))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path/'__init__.py',submodule_search_locations=[str(path)]);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
old=load('incise_bridge_old',snapshot/'baseline');new=load('incise_bridge_new',root/'plugins/hermes');standard=['table_edit','list_edit','section_edit','frontmatter_edit','table_get','md_tables','md_lists','md_outline'];tools=[{'type':'function','function':{'name':n,'parameters':{}}} for n in ['tool_search','tool_describe','tool_call']+standard]
def projections(plugin,profile,model,task):
 a=plugin.safe_routed.SafeRoutedAdapter(requested_profile=profile,standard_tools=standard,serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result)
 before=(root/task['fixture']).read_text();prompt=tasks.prompt_for(task,before);kw={'session_id':'reach','task_id':task['id'],'turn_id':'turn','model':model};context=a.pre_llm_call(user_message=prompt,**kw);request={'tools':tools,'messages':[{'role':'user','content':prompt}]};active=a.llm_request(request=request,**kw);state=a._states[a._key('reach',task['id'])]
 resolved=state.spec.resolved_arguments({}) if state.spec and state.spec.resolved_arguments else state.spec.arguments({}) if state.spec and not state.spec.schema['parameters'].get('required') else None
 if state.spec:state.completed=True
 completed=a.llm_request(request=request,**kw)
 return {'context':context,'active':active,'completed':completed,'resolved':resolved}
comparisons=[]
for model in ['gemma-4-26b','minicpm5-2b','ornith-1.5-9b-q8','inkling-2-mini-q3','sensenova-loop-9b-q8']:
 for profile in ['auto','safe-routed']:
  changed=[]
  for task in tasks.load_tasks():
   b=projections(old,profile,model,task);a=projections(new,profile,model,task)
   if a!=b:changed.append(task['id'])
  expected=model=='sensenova-loop-9b-q8' and profile=='safe-routed'
  if not expected:assert not changed,(model,profile,changed)
  comparisons.append({'model':model,'profile':profile,'tasks':48,'changed':changed})
report={'model_requests':0,'compared_request_lifecycle_projections':480,'scope':'Read-only CPU projections: pre-turn context, active/completed middleware payloads and resolved route arguments. No tool execution or model inference. All four prior model identities at auto/safe-routed and SenseNova auto unchanged; exact SenseNova explicit changes are listed.','comparisons':comparisons,'baseline_ref':'v0.8.0','adapter_sha256':hashlib.sha256((root/'plugins/hermes/safe_routed.py').read_bytes()).hexdigest(),'auditor_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
f=root/'bench/results/sensenova_loop_9b_q8_hermes_bridge_reach_v3_20261130.json';assert not f.exists();f.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
