from pathlib import Path
import hashlib,importlib,json,os,subprocess,sys,tarfile,tempfile,datetime,yaml,shutil
root=Path.cwd();work=Path('/private/tmp/incise-dev-preview-source-20261205');out=Path(__file__).resolve().parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=work/'target/release/incise'
steps={s.get('name'):s for s in yaml.safe_load((work/'.github/workflows/release.yml').read_text())['jobs']['package-hermes']['steps']}
for name in ['Create Hermes plugin archive','Verify Hermes plugin archive']:
 r=subprocess.run(['bash','-e','-c',steps[name]['run']],cwd=work,env={**os.environ,'COPYFILE_DISABLE':'1','GITHUB_REF_NAME':'v0.10.0-preview.2'},capture_output=True,text=True)
 (out/(name.lower().replace(' ','-')+'-v2.log')).write_text(r.stdout+r.stderr);assert r.returncode==0
archive=work/'dist/incise-hermes-v0.10.0-preview.2.tar.gz';installed=work/'hermes-preview-installed-v2';installed.mkdir()
with tarfile.open(archive) as tar:
 members=tar.getmembers();assert all(not m.issym() and not m.islnk() and (m.name=='incise' or m.name.startswith('incise/')) for m in members);tar.extractall(installed,filter='data')
 for m in members:
  if m.isfile():
   rel=Path(m.name).relative_to('incise');source=work/'LICENSE' if str(rel)=='LICENSE' else work/'skills/incise-check/SKILL.md' if str(rel)=='skills/incise-check/SKILL.md' else work/'plugins/hermes'/rel
   assert (installed/m.name).read_bytes()==source.read_bytes()
modules=sorted((installed/'incise').glob('*.py'));assert len(modules)==22
project=Path(tempfile.mkdtemp(prefix='incise-dev-preview-hermes-smoke-',dir='/private/tmp'));host=Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace');os.environ.update(INCISE_BIN=str(binary),INCISE_PROFILE='safe-routed',HERMES_WRITE_SAFE_ROOT=str(project));os.environ.pop('INCISE_MODEL_FAMILY',None);sys.path[:0]=[str(installed),str(host)]
import incise as plugin
from agent import file_safety
assert plugin.safety._fs is file_safety
for m in modules:importlib.import_module('incise'+('.'+m.stem if m.stem!='__init__' else ''))
path=project/'identity.md';shutil.copyfile(root/'bench/synthetic/mellum-kb-independent4-v1-20261204/identity.md',path);before=path.read_bytes();adapter=plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['md_tables','table_get','table_edit'],serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result);meta=dict(session_id='developer-preview-package',task_id='task',turn_id='turn');adapter.pre_llm_call(**meta,model='mellum21-instruct-q8',user_message=f'In `{path}`: In Materials, change Owner to Noor for the row with Material Linen. Preserve Quantity and the Loan stock table.');state=adapter._states[(meta['session_id'],meta['task_id'])];assert state.spec and state.spec.schema['name']=='table_update_cell_target';assert state.spec.hash==sha(path)
r=json.loads(adapter.tool_execution('table_update_cell_target',args={},next_call=lambda values:adapter.execute('table_update_cell_target',values,**meta),**meta));assert path.read_bytes()==before.replace(b'| Linen | 3 rolls | Shelf A | Rae |',b'| Linen | 3 rolls | Shelf A | Noor |');assert r['verification']['verified'] and r['verification']['report']['hash']==sha(path)
shutil.copyfile(archive,out/archive.name);report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Final developer-preview Hermes archive exact source members,all22 modules import through actual installed Hermes file safety,and real guarded semantic edit with final-hash check. No model calls or Hermes reliability claim.','archive_sha256':sha(archive),'modules':22,'version':yaml.safe_load((installed/'incise/plugin.yaml').read_text())['version'],'actual_host_file_guard':True,'semantic_smoke_pass':True,'smoke_check':r['verification']['report'],'actual_model_calls':0,'model_qualification_gate':False};(out/'hermes-package-proof.json').write_text(json.dumps(report,indent=2)+'\n');print({'modules':22,'semantic_smoke':True,'model_calls':0})
