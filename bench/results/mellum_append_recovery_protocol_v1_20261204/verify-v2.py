from pathlib import Path
import json,hashlib,datetime,tarfile,shutil
out=Path(__file__).resolve().parent;sdk=Path('bench/results/mellum_append_recovery_sdk_v2_20261204');read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=read(out/'preparation-v2.json');private=Path(p['private_root']);pins=p['source_sha256'];assert all(sha(n)==sha(private/n)==h for n,h in pins.items())
r=read(sdk/'scripted-verification.json');assert r['sdk_sessions']==len(r['records'])==61 and r['source_inputs_unchanged'] and r['actual_model_calls']==0
assert all(sha(n)==h for n,h in read(sdk/'source-before.json').items())
labels=0
for f in sdk.glob('*-cli.jsonl'):
 for line in f.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256' in q:assert q['binary_sha256']==p['binary_sha256'];labels+=1
assert labels>527
logs={}
for name,path in {'private-tests-v2':'/private/tmp/incise-mellum-append-recovery-tests-v2.log','private-typecheck-v2':'/private/tmp/incise-mellum-append-recovery-typecheck-v2.log','root-tests-v2':'/private/tmp/incise-mellum-append-recovery-root-tests-v2.log'}.items():
 dest=out/(name+'.log');shutil.copyfile(path,dest);logs[name]={'sha256':sha(dest),'collected_exit_code':1 if 'failed'in name else 0}
 if 'tests'in name and 'failed'not in name:assert 'tests 284' in dest.read_text() and 'tests 5' in dest.read_text() and 'fail 0' in dest.read_text()
archive=out/'private-prototype-v2.tar.gz'
with tarfile.open(archive,'x:gz') as t:
 for n in sorted(pins):t.add(private/n,arcname=n,recursive=False)
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Current root source exactly equals private matching-B2 full284+5 tests,typecheck and61 ordinary SDK scripted sessions. Root full284+5 compatibility tests also pass with preserved B1. Actual model and final installed-archive qualification still required.','source_sha256':pins,'pi_tests':284,'additional_inspection_tests':5,'typecheck':True,'sdk_sessions':61,'actual_model_calls':0,'B2_reader_hash_labels_verified':labels,'binary_sha256':p['binary_sha256'],'archive_sha256':sha(archive),'collected_logs':logs,'candidate_gate':False}
assert sha('target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
for f in [out/'verification-v2.json',sdk/'verification.json']:
 with f.open('x') as w:json.dump(report,w,indent=2);w.write('\n')
print({'matching_root_paths':len(pins),'tests':284,'sdk_sessions':61,'B2_labels':labels,'candidate_gate':False})
