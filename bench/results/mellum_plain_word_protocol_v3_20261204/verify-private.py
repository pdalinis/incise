from pathlib import Path
import json,hashlib,datetime,shutil,tarfile
out=Path(__file__).resolve().parent;read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();p=read(out/'preparation-v2.json');private=Path(p['private_root']);pins=p['source_sha256'];assert all(sha(private/n)==h for n,h in pins.items())
r=read(out/'scripted-verification.json');assert r['sdk_sessions']==len(r['records'])==69 and r['actual_model_calls']==0 and r['source_inputs_unchanged'] and all(sha(n)==h for n,h in read(out/'source-before.json').items())
different=[n for n,h in pins.items() if sha(n)!=h];assert set(different)=={'plugins/pi/extension/mellum-arguments.ts','plugins/pi/test/mellum-intent-veto.test.ts'}
labels=0
for f in out.glob('*-cli.jsonl'):
 for line in f.read_text().splitlines():
  q=json.loads(line)
  if 'binary_sha256'in q:assert q['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11';labels+=1
for tag,source in [('private-tests-final','/private/tmp/incise-mellum-plain-word-tests-v4.log'),('private-typecheck-final','/private/tmp/incise-mellum-plain-word-typecheck-v3.log')]:
 dest=out/(tag+'.log');shutil.copyfile(source,dest)
 if 'tests'in tag:assert 'tests 292' in dest.read_text() and 'tests 5' in dest.read_text() and 'fail 0' in dest.read_text()
with tarfile.open(out/'private-prototype-final-v3.tar.gz','x:gz') as t:
 for n in sorted(pins):t.add(private/n,arcname=n,recursive=False)
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Private prototype only. Root remains old source for diagnostic78 until audited closure. Positive plain item placement avoids the Check command collision while unrequested removal remains refused,including mixed state requests. Scripted proof includes refused Store removal then correct Check insertion and full-file comparison. Reopen,heading scope and false completion failures remain unresolved.','source_sha256':pins,'root_different_paths':different,'pi_tests':292,'additional_tests':5,'typecheck':True,'sdk_sessions':69,'B2_reader_hash_labels_verified':labels,'actual_model_calls':0,'candidate_gate':False}
with (out/'verification.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({k:report[k] for k in ['pi_tests','additional_tests','sdk_sessions','B2_reader_hash_labels_verified','candidate_gate']})
