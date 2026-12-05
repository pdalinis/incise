"""Admit independent Pi qualification only after complete original Pi regression."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.path.insert(0,'bench');import mellum_kb_audit_v5 as workflow;import mellum_kb_contract_audit_v1 as contract
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
p=Path('bench/mellum_pi_kb_regression_v45_original_20261204_plan.json');d=read(p);pool=Path(d['results_dir']);closeout=read(pool/'closeout.json')
assert closeout['process_exit']==0 and closeout['n']==closeout['pass']==closeout['manual_reviews']==56 and closeout['contract_gate']
w=workflow.audit(p.resolve(),pool/'manual-reply-reviews.json');c=contract.audit(p.resolve());assert w['candidate_gate'] and w['pass']==w['regraded_trials']==56 and c['contract_gate'] and c['n']==56
assert all(sha(p)==h for p,h in d['source_sha256'].items())
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pi-only original regression entry to independent46 under user-authorized release fallback;not Hermes or global release qualification.','pi':{'n':56,'pass':56},'contract_gate':True,'evidence_sha256':{str(pool/name):sha(pool/name) for name in ['closeout.json','verification.json','manual-reply-reviews.json']},'candidate_gate':True,'release_candidate_gate':False,'producer_sha256':sha(__file__)}
with (Path(__file__).resolve().parent/'pi-original-entry.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps(report))
