from pathlib import Path
import hashlib,importlib,json,os,subprocess,sys,tarfile
import yaml
root=Path('/Users/peter/projects/fastmd');work=Path('/private/tmp/incise-mellum-paired-package-preflight-v7');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prep=json.loads((work/'preparation.json').read_text());workflow=work/'.github/workflows/release.yml';steps={s.get('name'):s for s in yaml.safe_load(workflow.read_text())['jobs']['package-hermes']['steps']}
env=dict(os.environ,COPYFILE_DISABLE='1',GITHUB_REF_NAME='v0.10.0-preview.2');runs=[]
for name in ['Create Hermes plugin archive','Verify Hermes plugin archive']:
 run=subprocess.run(['bash','-e','-c',steps[name]['run']],cwd=work,env=env,capture_output=True,text=True,check=True);runs.append({'step':name,'exit':run.returncode})
archive=work/'dist/incise-hermes-v0.10.0-preview.2.tar.gz';unpack=work/'hermes-installed';unpack.mkdir();modules=[]
with tarfile.open(archive) as tar:
 members=tar.getmembers();assert all(m.name=='incise' or m.name.startswith('incise/') for m in members);assert not any('/._' in m.name or m.issym() or m.islnk() for m in members);tar.extractall(unpack,filter='data')
 for m in members:
  if m.isfile() and m.name.endswith('.py') and m.name.count('/')==1:
   name=m.name.split('/')[-1];modules.append(name);assert (unpack/m.name).read_bytes()==(root/'plugins/hermes'/name).read_bytes()
 assert (unpack/'incise/examples/mellum-models.json').read_bytes()==(root/'plugins/hermes/examples/mellum-models.json').read_bytes()
version=yaml.safe_load((unpack/'incise/plugin.yaml').read_text())['version'];assert version==prep['prospective_version']
binary=work/'target/release/incise';assert subprocess.check_output([binary,'--version'],text=True).strip()=='incise '+version
host_root=Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace').resolve()
sys.path.insert(0,str(host_root))
os.environ.update(INCISE_BIN=str(binary),INCISE_PROFILE='safe-routed');sys.path.insert(0,str(unpack))
for name in sorted(modules):importlib.import_module('incise'+('.'+name[:-3] if name!='__init__.py' else ''))
from incise import runner,schema_cache
assert runner.available() is None;tools=schema_cache.edit_tools();names={t['name'] for t in tools};assert {'table_edit','frontmatter_edit','section_edit','list_edit'}<=names,names
schemas={}
for profile in ['measured','safe-small']:
 args=['schema','--profile',profile];measured=subprocess.check_output([root/'target/debug/incise',*args]);release=subprocess.check_output([binary,*args]);assert measured==release
 schemas[profile]={'sha256':hashlib.sha256(release).hexdigest(),'bytes':len(release),'equal_to_measured_binary':True}
# Exercise the actual extracted package and installed host guards, without stubs.
import tempfile,shutil
from unittest.mock import patch
from incise import safe_routed as adapter_module
import incise as packaged_plugin
from agent import file_safety
assert packaged_plugin.safety._fs is file_safety
assert Path(file_safety.__file__).resolve().is_relative_to(host_root)
project=Path(tempfile.mkdtemp(prefix='incise-packaged-mellum-child-')).resolve()
os.environ['HERMES_WRITE_SAFE_ROOT']=str(project)
source=root/'bench/synthetic/mellum-hermes-normal-independent3-v1-20261204/harbor.md'
document=project/'harbor.md';shutil.copyfile(source,document);before=document.read_bytes()
adapter=adapter_module.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['md_outline','section_edit'],serialize_write=packaged_plugin._serialize_write,tool_error=packaged_plugin.tool_error,tool_result=packaged_plugin.tool_result)
meta=dict(session_id='packaged-child',task_id='task',turn_id='turn')
prompt=f'In `{document}`: Only if Tern still contains a Dependencies child, append "Inspection booked." to Tern\'s own body. Otherwise leave everything alone.'
with patch.object(adapter_module,'_run_read',wraps=adapter_module._run_read) as read:
 adapter.pre_llm_call(**meta,model='mellum21-instruct-q8',user_message=prompt)
assert read.call_count==1 and read.call_args.args[0]=='outline'
state=adapter._states[(meta['session_id'],meta['task_id'])];assert state.policy is None and state.spec is not None and state.spec.hash==hashlib.sha256(before).hexdigest()
assert document.read_bytes()==before
result=json.loads(adapter.tool_execution('section_append_target',args={},next_call=lambda args:adapter.execute('section_append_target',args,**meta),**meta))
sys.path.insert(0,str(root/'bench'));import incise_ops
expected,error=incise_ops.apply_op(before.decode(),'section-append',{'section':{'path':'Harbor notebook > Projects > Tern'},'text':'Inspection booked.'});assert error is None and document.read_bytes()==expected.encode()
assert result['verification']['verified'] is True and result['verification']['report']['hash']==sha(document)
canary={'extracted_module':str(Path(packaged_plugin.__file__).resolve()),'actual_installed_file_safety_module':str(Path(file_safety.__file__).resolve()),'file_guards_stubbed':False,'write_safe_root':str(project),'actual_outline_reader_calls':read.call_count,'prepared_arguments':state.spec.arguments({}),'whole_document_independent_oracle_match':True,'mutation':result,'actual_model_calls':0,'scope':'Actual extracted archive integration with real installed Hermes file guards and matching CLI2; no normal Hermes CLI/model or strict OS sandbox claim.'}


# Exercise the newly shipped complete deletion route from the extracted archive.
delete_document=project/'atlas.md';shutil.copyfile(root/'bench/synthetic/mellum-kb-v4-20261204/atlas.md',delete_document)
delete_before=delete_document.read_bytes()
delete_adapter=adapter_module.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['frontmatter_get','frontmatter_edit'],serialize_write=packaged_plugin._serialize_write,tool_error=packaged_plugin.tool_error,tool_result=packaged_plugin.tool_result)
delete_meta=dict(session_id='packaged-delete',task_id='task',turn_id='turn')
with patch.object(adapter_module,'_run_read',wraps=adapter_module._run_read) as delete_read:
 delete_adapter.pre_llm_call(**delete_meta,model='mellum21-instruct-q8',user_message=f'In `{delete_document}`: Remove the visits key entirely from frontmatter.')
delete_state=delete_adapter._states[(delete_meta['session_id'],delete_meta['task_id'])]
assert delete_read.call_count==1 and delete_read.call_args.args[0]=='keys'
assert delete_state.spec and delete_state.spec.arguments({})=={'key':'visits'} and delete_state.spec.hash==hashlib.sha256(delete_before).hexdigest()
assert delete_document.read_bytes()==delete_before
delete_result=json.loads(delete_adapter.tool_execution('frontmatter_delete_target',args={},next_call=lambda args:delete_adapter.execute('frontmatter_delete_target',args,**delete_meta),**delete_meta))
delete_expected,delete_error=incise_ops.apply_op(delete_before.decode(),'frontmatter-delete',{'key':'visits'})
assert delete_error is None and delete_document.read_bytes()==delete_expected.encode()
assert delete_result['verification']['verified'] is True and delete_result['verification']['report']['hash']==sha(delete_document)
delete_canary={'actual_keys_reader_calls':delete_read.call_count,'prepared_arguments':delete_state.spec.arguments({}),'whole_document_independent_oracle_match':True,'mutation':delete_result,'file_guards_stubbed':False,'actual_model_calls':0}


# Verify the newly shipped ordered-row binding from the actual extracted archive.
row_document=project/'studio.md';shutil.copyfile(root/'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md',row_document)
row_before=row_document.read_bytes()
row_adapter=adapter_module.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['md_tables','table_edit'],serialize_write=packaged_plugin._serialize_write,tool_error=packaged_plugin.tool_error,tool_result=packaged_plugin.tool_result)
row_meta=dict(session_id='packaged-row',task_id='task',turn_id='turn')
with patch.object(adapter_module,'_run_read',wraps=adapter_module._run_read) as row_read:
 row_adapter.pre_llm_call(**row_meta,model='mellum21-instruct-q8',user_message=f'In `{row_document}`: Add this material entry at the end of Materials: Cotton tape, 4 spools, Shelf B, Noor.')
row_state=row_adapter._states[(row_meta['session_id'],row_meta['task_id'])]
assert row_read.call_count==1 and row_read.call_args.args[0]=='tables'
assert row_state.spec and row_state.spec.arguments({})=={'table':{'heading':'Studio notebook > Materials','ordinal':0},'values':['Cotton tape','4 spools','Shelf B','Noor']}
assert row_state.spec.hash==hashlib.sha256(row_before).hexdigest() and row_document.read_bytes()==row_before
row_result=json.loads(row_adapter.tool_execution('table_add_row_target',args={},next_call=lambda args:row_adapter.execute('table_add_row_target',args,**row_meta),**row_meta))
row_expected,row_error=incise_ops.apply_op(row_before.decode(),'table-add-row',row_state.spec.arguments({}));assert row_error is None and row_document.read_bytes()==row_expected.encode()
assert row_result['verification']['verified'] is True and row_result['verification']['report']['hash']==sha(row_document)
row_canary={'actual_tables_reader_calls':row_read.call_count,'prepared_arguments':row_state.spec.arguments({}),'whole_document_independent_oracle_match':True,'mutation':row_result,'file_guards_stubbed':False,'actual_model_calls':0}

report={'scope':'Unpublished private prospective paired-version package preflight, not final RC or model qualification. Current checkout and measured binary remain unchanged.','prospective_version':version,'hermes_archive_sha256':sha(archive),'hermes_module_count':len(modules),'hermes_modules':sorted(modules),'hermes_recipe_steps':runs,'archive_members_verified':True,'mellum_example_included':True,'packaged_plugin_schema_bootstrap_tools':sorted(names),'release_binary_sha256':sha(binary),'release_cli_version':subprocess.check_output([binary,'--version'],text=True).strip(),'schema_equivalence':schemas,'release_workflow_sha256':sha(workflow),'packaged_conditional_canary':canary,'packaged_metadata_delete_canary':delete_canary,'packaged_ordered_row_canary':row_canary,'candidate_gate':False}
with (work/'hermes-package-proof.json').open('x') as out:json.dump(report,out,indent=2);out.write('\n')
print('private Hermes archive',len(modules),'modules; schema bootstrap',len(names),'tools; both CLI schema profiles byte-identical to measured binary')
