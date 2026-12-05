from pathlib import Path
import json,hashlib,datetime
out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=read(out/'preparation.json');package=read(out/'pi-package-proof.json');sdk=out/'installed-scripted-sdk';r=read(sdk/'scripted-verification.json')
assert all(sha(n)==h for n,h in p['source_sha256'].items()) and len(p['rust_inputs'])==37 and all(sha(n)==h for n,h in p['rust_inputs'].items())
assert len(package['archive_and_installed_files_byte_verified'])==45 and r['sdk_sessions']==len(r['records'])==61 and r['actual_model_calls']==0 and r['source_inputs_unchanged']
assert all(sha(n)==h for n,h in read(sdk/'source-before.json').items())
binary=package['resolver']['selected']['path'];assert package['resolver']['selected']['source']=='package' and sha(binary)==p['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11'
assert 'extension/mellum-section-scope.ts' in [f['path'] for f in package['archive_and_installed_files_byte_verified']]
labels=0
for f in sdk.glob('*-cli.jsonl'):
 for line in f.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256' in q:assert q['binary_sha256']==sha(binary);labels+=1
assert labels==743
assert sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Unpublished frozen recovery67 Pi source archives,normal peers/native resolver and actual installed-code61 scripted SDK sessions. Private exact-source full284+5 tests/typecheck already pass with B2. Code/source matching verified;root documentation is not final and release archives must be regenerated after final doc promotion. Not model qualification or publication.','source_inputs_verified':len(p['source_sha256']),'matching_rust_inputs':37,'pi_tests':284,'additional_inspection_tests':5,'typecheck':True,'archive_installed_files_verified':45,'installed_sdk_version':'1.7.0','native_resolver_without_override':package['resolver'],'installed_code_scripted_sessions':61,'B2_reader_hash_labels_verified':labels,'actual_model_calls':0,'private_root':p['private_root'],'installed_root':package['installed_root'],'proof_sha256':{str(f):sha(f) for f in [out/'preparation.json',out/'pi-package-proof.json',sdk/'scripted-verification.json']},'limitations':'Local Apple Silicon only;cross-platform CI,final docs/packages and complete actual model qualification remain. Scripted SDK uses a CLI observer pointing to the installed native binary;separate resolver smoke proves native selection without override.','candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({'archive_files':45,'installed_SDK_sessions':61,'actual_B2_labels':labels,'actual_model_calls':0,'candidate_gate':False})
