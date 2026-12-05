"""Close complete original scripted normal-host preflight after terminal0."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench')
import mellum_hermes_normal_audit_v8 as auditor
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
path=Path('bench/mellum_hermes_normal_v78_original_20261204_plan.json')
plan=json.loads(path.read_text());pool=Path(plan['results']['cpu'])
summary=json.loads((pool/'summary.json').read_text());assert summary['recorded_turns']==72 and summary['actual_provider_requests']==0 and summary['stopped'] is None
v=auditor.audit(path.resolve(),'cpu',None);assert v['n']==v['pass']==72 and v['execution_gate'] and not v['candidate_gate']
f=json.loads(Path('bench/results/mellum_original_regression_freeze_v4_20261204.json').read_text());assert all(sha(p)==h for p,h in f['source_union_sha256'].items())
for name,data in [('verification.json',v),('closeout.json',{'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Scripted original normal-host preflight only;no model accuracy.','process_exit':0,'n':72,'pass':72,'execution_gate':True,'actual_model_calls':0,'source_union_verified':len(f['source_union_sha256']),'candidate_gate':False,'producer_sha256':sha(__file__)})]:
    with (pool/name).open('x') as stream:json.dump(data,stream,indent=2);stream.write('\n')
print(json.dumps({'n':72,'pass':72,'execution_gate':True,'model_calls':0}))
