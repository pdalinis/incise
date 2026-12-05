from pathlib import Path
import datetime,hashlib,json,re,shutil,tarfile
root=Path.cwd();out=root/'bench/results/mellum_paired_package_preflight_v9_20261204';work=Path('/private/tmp/incise-mellum-paired-package-preflight-v3');old=root/'bench/results/mellum_paired_package_preflight_v8_20261204';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prep=json.loads((out/'preparation.json').read_text());checks=json.loads((out/'checks.json').read_text());assert checks['pass'] and len(checks['checks'])==5
for name,h in prep['source_sha256'].items():assert sha(root/name)==h,name
freeze=json.loads((root/'bench/results/mellum_child_condition_host_freeze_v1_20261204.json').read_text());assert all(sha(root/p)==h for p,h in freeze['source_union_sha256'].items())
assert sum(line.startswith('  ok') for line in (out/'hermes-plugin.log').read_text().splitlines())==897
log=(out/'pi-tests.log').read_text();assert sum(int(x) for x in re.findall(r'^ℹ tests (\d+)$',log,re.M))==205
assert sum(int(x) for x in re.findall(r'^ℹ pass (\d+)$',log,re.M))==205 and all(int(x)==0 for x in re.findall(r'^ℹ fail (\d+)$',log,re.M))
assert 'Ran 88 tests' in (out/'mellum-boundaries.log').read_text()
records=[]
for name,prefix in [('pi-incise-0.10.0-preview.2.tgz',work/'plugins/pi'),('pdalinis-pi-incise-darwin-arm64-0.10.0-preview.2.tgz',work/'plugins/pi/native/darwin-arm64')]:
 members=[]
 with tarfile.open(old/name) as tar:
  for m in tar.getmembers():
   if not m.isfile():continue
   rel=Path(m.name).relative_to('package');expected=prefix/rel;data=tar.extractfile(m).read()
   if name.startswith('pdalinis-'):
    if str(rel)=='bin/incise':expected=work/'target/release/incise'
    elif str(rel)=='LICENSE':expected=work/'LICENSE'
    elif str(rel)=='SHA256SUMS':
     assert data.decode()==sha(work/'target/release/incise')+'  bin/incise\n';members.append({'member':m.name,'sha256':hashlib.sha256(data).hexdigest(),'source':'generated digest of matching native binary'});continue
   assert expected.is_file() and data==expected.read_bytes(),m.name
   members.append({'member':m.name,'sha256':hashlib.sha256(data).hexdigest(),'private_source':str(expected.relative_to(work))})
 records.append({'archive':str((old/name).relative_to(root)),'archive_sha256':sha(old/name),'files':len(members),'all_members_equal_current_private_inputs':True,'members':members})
assert [x['files'] for x in records]==[34,5]
bridge={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Byte identity bridge for unchanged Pi main/native packages after Hermes-only fix. Every archive file equals current matching-version private inputs or the exact generated binary digest. No new npm install is claimed.','packages':records,'prior_actual_install_proof':str((old/'pi-package-proof.json').relative_to(root)),'prior_actual_install_proof_sha256':sha(old/'pi-package-proof.json'),'private_pi_tests_passed':205,'private_pi_typecheck_passed':True,'candidate_gate':False}
(out/'pi-package-source-bridge.json').write_text(json.dumps(bridge,indent=2)+'\n')
shutil.copyfile(work/'hermes-package-proof.json',out/'hermes-package-proof.json');archive=work/'dist/incise-hermes-v0.10.0-preview.2.tar.gz';shutil.copyfile(archive,out/archive.name)
hermes=json.loads((out/'hermes-package-proof.json').read_text());canary=hermes['packaged_conditional_canary'];assert hermes['hermes_module_count']==22 and canary['whole_document_independent_oracle_match'] and canary['file_guards_stubbed'] is False
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Current Hermes direct-child fixed source private matching-version package checks and extracted archive integration. Unchanged Pi actual-install proof retained via complete archive byte identity bridge. No model qualification, new Rust build or all-platform CI claim.','private_root':str(work),'prospective_version':'0.10.0-preview.2','version_applied_to_root':False,'version_reserved_or_published':False,'checks':{'hermes_assertions':897,'pi_tests':205,'mellum_boundaries':88,'pi_typecheck':True,'matching_version_configuration_checks':2,'hermes_archive_modules':22,'packaged_conditional_actual_host_guards':True,'packaged_conditional_actual_outline_calls':1,'packaged_conditional_whole_document_oracle':True,'packaged_conditional_final_hash_check':True,'unchanged_pi_package_files_verified':39},'source_inputs_verified':len(prep['source_sha256']),'frozen_inputs_verified':len(freeze['source_union_sha256']),'rust_build':'Reused the exact existing private CLI2 after verifying all37 Rust/manifest inputs; both actual schema profiles byte-identical to measured CLI1. No newly rerun Rust/differential result.','evidence_sha256':{str(p.relative_to(root)):sha(p) for p in [out/'preparation.json',out/'checks.json',out/'hermes-package-proof.json',out/archive.name,out/'pi-package-source-bridge.json']},'still_required':['new Hermes full/fresh CPU gates','current full and fresh actual-model cohorts in both hosts','final version availability/source bridge and all-platform CI','accurate final docs/site and release publication'],'candidate_gate':False}
(out/'closeout.json').write_text(json.dumps(report,indent=2)+'\n');(out/'closeout.py').write_text(Path(__file__).read_text());print(json.dumps({k:report[k] for k in ['checks','source_inputs_verified','frozen_inputs_verified','candidate_gate']}))
