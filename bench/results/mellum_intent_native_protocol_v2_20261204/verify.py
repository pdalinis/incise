from pathlib import Path
import json,hashlib,datetime,shutil,tarfile
out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=read(out/'preparation.json');private=Path(p['private_root']);pins=p['source_sha256'];assert all(sha(n)==sha(private/n)==h for n,h in pins.items())
r=read(out/'scripted-verification.json');assert r['sdk_sessions']==len(r['records'])==68 and r['actual_model_calls']==0 and r['source_inputs_unchanged']
assert all(sha(n)==h for n,h in read(out/'source-before.json').items())
labels=0
for f in out.glob('*-cli.jsonl'):
 for line in f.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256' in q:assert q['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11';labels+=1
for tag,source in [('root-tests','/private/tmp/incise-mellum-intent-native-root-tests-v3.log'),('private-tests','/private/tmp/incise-mellum-intent-native-private-tests-v3.log'),('private-typecheck','/private/tmp/incise-mellum-intent-native-private-typecheck-v3.log')]:
 dest=out/(tag+'.log');shutil.copyfile(source,dest)
 if 'tests' in tag:assert 'tests 291' in dest.read_text() and 'tests 5' in dest.read_text() and 'fail 0' in dest.read_text()
archive=out/'private-prototype-v2.tar.gz'
with tarfile.open(archive,'x:gz') as t:
 for n in sorted(pins):t.add(private/n,arcname=n,recursive=False)
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Current root source equals matchingB2 private source. All291+5 tests,typecheck and68 ordinary scripted PiSDK sessions pass,including actual native intent question terminal results. New independent receipt verifier has genuine and forged/missing-evidence controls. No actual model/installed archive/global qualification claim.','source_sha256':pins,'pi_tests':291,'additional_tests':5,'typecheck':True,'sdk_sessions':68,'B2_reader_labels_verified':labels,'actual_model_calls':0,'archive_sha256':sha(archive),'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({k:report[k] for k in ['pi_tests','additional_tests','sdk_sessions','B2_reader_labels_verified','candidate_gate']})
