"""Actual extracted plugin with installed guards and private matching CLI; zero model calls."""
from pathlib import Path
from unittest.mock import patch
import datetime,hashlib,json,os,shutil,sys,tempfile
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v7');out=root/'bench/results/mellum_paired_package_preflight_v13_20261204';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
host=Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace');sys.path.insert(0,str(host));sys.path.insert(0,str(work/'hermes-installed'));sys.path.insert(0,str(root/'bench'))
project=Path(tempfile.mkdtemp(prefix='incise-installed-between-',dir='/private/tmp'));os.environ.update(INCISE_BIN=str(work/'target/release/incise'),INCISE_PROFILE='safe-routed',HERMES_WRITE_SAFE_ROOT=str(project));os.environ.pop('INCISE_MODEL_FAMILY',None)
import incise as plugin
from incise import safe_routed
from agent import file_safety
import incise_ops
assert plugin.safety._fs is file_safety and Path(file_safety.__file__).resolve().is_relative_to(host)
path=project/'studio.md';shutil.copyfile(root/'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md',path);before=path.read_bytes()
adapter=safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',standard_tools=['md_lists','list_get','list_edit'],serialize_write=plugin._serialize_write,tool_error=plugin.tool_error,tool_result=plugin.tool_result);meta=dict(session_id='installed-between',task_id='task',turn_id='turn')
with patch.object(safe_routed,'_run_read',wraps=safe_routed._run_read) as reads:
 adapter.pre_llm_call(**meta,model='mellum21-instruct-q8',user_message=f'In `{path}`: In Session order, place "Questions" after Demonstration and before Cleanup.')
state=adapter._states[(meta['session_id'],meta['task_id'])];assert state.spec and state.spec.hash==hashlib.sha256(before).hexdigest() and path.read_bytes()==before
args=state.spec.arguments({});assert args=={'list':{'heading':'Studio notebook > Session order','ordinal':0},'text':'Questions','after':'Demonstration'}
result=json.loads(adapter.tool_execution('list_append_target',args={},next_call=lambda args:adapter.execute('list_append_target',args,**meta),**meta))
expected,error=incise_ops.apply_op(before.decode(),'list-add-item',args);assert error is None and path.read_bytes()==expected.encode();assert result['verification']['verified'] and result['verification']['report']['hash']==sha(path)
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':__doc__,'extracted_plugin':str(Path(plugin.__file__).resolve()),'actual_file_safety_module':str(Path(file_safety.__file__).resolve()),'file_guards_stubbed':False,'reader_operations':[c.args[0] for c in reads.call_args_list],'whole_document_independent_oracle_match':True,'prepared_arguments':args,'mutation':result,'actual_model_calls':0,'candidate_gate':False}
with (out/'hermes-two-anchor-canary.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps({'oracle_match':True,'final_hash_verified':True,'readers':r['reader_operations']}))
