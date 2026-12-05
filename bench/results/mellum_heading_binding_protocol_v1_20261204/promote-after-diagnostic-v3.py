"""Only promote the proven private source after the entire frozen diagnostic closes."""
from pathlib import Path
import datetime,hashlib,json,shutil
root=Path.cwd();private=Path('/private/tmp/incise-mellum-heading-candidate-v1');out=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
close=Path('bench/results/mellum_pi_kb_diagnostic_v64_remaining_20261204/closeout.json');d=read(close)
assert d['planned']==d['recorded']==26 and d['stopped'] is None and d['source_union_still_matches']
assert set(d['failed_cases'])<= {'study-rename','audit-level','archive-leaf','two-paragraphs','child-condition'},'Newly unaddressed diagnostic failure;do not promote this prototype'
assert read('bench/results/mellum_pi_kb_diagnostic_v64_remaining_20261204/parent-terminal.json')['exit_code']==0
f=read('bench/results/mellum_plain_list_source_freeze_v1_20261204.json');assert all(sha(p)==h for p,h in f['source_sha256'].items())
p=read(out/'private-prototype-verification-v4.json');assert p['pi_tests']==280 and p['sdk_sessions']==56 and p['typecheck'] and p['actual_model_calls']==0
assert all(sha(private/n)==h for n,h in p['private_source_sha256'].items())
changed={n:h for n,h in p['private_source_sha256'].items() if not(root/n).exists() or sha(root/n)!=h}
assert changed and all(n.startswith(('plugins/pi/extension/','plugins/pi/test/')) and n.endswith('.ts') for n in changed)
b1='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9';b2='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11'
assert sha(root/'target/debug/incise')==b1 and sha(private/'target/debug/incise')==b2
before={n:sha(root/n) if(root/n).exists() else None for n in changed}
with (out/'root-promotion-before-v3.json').open('x') as w:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Pre-mutation root source and completed diagnostic proof;not qualification.','diagnostic_sha256':sha(close),'private_proof_sha256':sha(out/'private-prototype-verification-v4.json'),'files_before_sha256':before,'files_after_expected_sha256':changed,'candidate_gate':False},w,indent=2);w.write('\n')
for n,h in changed.items():
 dest=root/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(private/n,dest);assert sha(dest)==h
assert sha(root/'target/debug/incise')==b1 and sha(private/'target/debug/incise')==b2
with (out/'root-promotion-verification-v3.json').open('x') as w:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Byte-exact private TS promotion only after complete26 diagnostic review and no newly unaddressed failures. Root unit/SDK/focused checks and full actual200 still required;not RC.','changed_paths':changed,'unchanged_B1':b1,'matching_B2':b2,'diagnostic_failures_retained':d['failed_cases'],'candidate_gate':False},w,indent=2);w.write('\n')
print({'changed_TS_paths':len(changed),'B1_preserved':True,'actual_model_calls':0,'candidate_gate':False})
