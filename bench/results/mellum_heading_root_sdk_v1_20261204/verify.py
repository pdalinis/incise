from pathlib import Path
import json,hashlib,datetime
root=Path.cwd();out=Path(__file__).resolve().parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
p=read('bench/results/mellum_heading_binding_protocol_v1_20261204/private-prototype-verification-v4.json');assert p['pi_tests']==280 and p['sdk_sessions']==56 and all(sha(n)==h for n,h in p['private_source_sha256'].items())
r=read(out/'scripted-verification.json');assert r['sdk_sessions']==len(r['records'])==56 and r['source_inputs_unchanged'] and r['actual_model_calls']==0
assert all(sha(n)==h for n,h in read(out/'source-before.json').items())
labels=0
for n in out.glob('*-cli.jsonl'):
 for line in n.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256' in q:
   assert q['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11';labels+=1
assert labels>471
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Promoted root TS source exactly matches private matching-B2 full280+5 tests/typecheck. Root compatibility tests also use preserved B1;actual normal SDK56 uses B2 with independently verified actual reader labels. No model qualification or final installed-archive claim.','pi_tests':280,'additional_inspection_tests':5,'typecheck':True,'sdk_sessions':56,'actual_model_calls':0,'source_sha256':p['private_source_sha256'],'B2_reader_hash_labels_verified':labels,'binary_sha256':p['binary_sha256'],'root_B1_preserved':sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9','candidate_gate':False}
assert report['root_B1_preserved']
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({'root_matching_paths':len(report['source_sha256']),'sdk_sessions':56,'labels':labels,'candidate_gate':False})
