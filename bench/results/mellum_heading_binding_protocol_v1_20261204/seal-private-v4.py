from pathlib import Path
import datetime,hashlib,json,tarfile
out=Path(__file__).resolve().parent;private=Path('/private/tmp/incise-mellum-heading-candidate-v1')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
base=read(out/'private-prototype-verification-v3.json');f=read('bench/results/mellum_plain_list_source_freeze_v1_20261204.json');assert all(sha(n)==h for n,h in f['source_sha256'].items())
proof=Path('bench/results/mellum_heading_private_sdk_v8_20261204/scripted-verification.json');sdk=read(proof);assert sdk['sdk_sessions']==len(sdk['records'])==56 and sdk['source_inputs_unchanged'] and sdk['actual_model_calls']==0
assert all(sha(n)==h for n,h in read(proof.with_name('source-before.json')).items())
assert 'ℹ tests 280' in Path('/private/tmp/incise-mellum-heading-all-tests-v5.log').read_text()
assert 'ℹ fail 0' in Path('/private/tmp/incise-mellum-heading-all-tests-v5.log').read_text()
labels=0
for n in proof.parent.glob('*-cli.jsonl'):
 for line in n.read_text().splitlines():
  r=json.loads(line)
  if 'binary_sha256' in r:
   assert r['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11';labels+=1
assert labels>471
names=base['private_source_sha256'];archive=out/'private-prototype-v4.tar.gz'
with tarfile.open(archive,'x:gz') as t:
 for n in sorted(names):t.add(private/n,arcname=n,recursive=False)
base.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Private v4 complete positive Provided paragraph grammar repair plus v3 heading/serial/compound source. Actual root diagnostic finished unchanged. Full280+5 matching B2 tests and typecheck passed;56 scripted SDK sessions passed,zero actual model calls. Not root promotion or qualification.',pi_tests=280,sdk_sessions=56,private_source_sha256={n:sha(private/n) for n in names},archive_sha256=sha(archive),sdk_proof=str(proof),sdk_proof_sha256=sha(proof),B2_reader_hash_labels_verified=labels)
with (out/'private-prototype-verification-v4.json').open('x') as w:json.dump(base,w,indent=2);w.write('\n')
print({'archive':str(archive),'B2_labels':labels,'sdk_sessions':56,'candidate_gate':False})
