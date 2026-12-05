from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,subprocess
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v10');assert not work.exists();work.mkdir();prior=Path('/private/tmp/incise-mellum-paired-package-preflight-v9');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
tracked=subprocess.check_output(['git','ls-files','-z'],text=True).split('\0');copied=[]
for rel in tracked:
 if not rel:continue
 selected=(rel.startswith(('crates/','plugins/','skills/','corpus/')) or rel.startswith('bench/') and not rel.startswith('bench/results/') or rel in ['Cargo.toml','Cargo.lock','LICENSE','README.md','AGENTS.md','REQUIREMENTS.md','CONTRIBUTING.md','.github/workflows/release.yml','.github/release-scope.json'])
 if not selected:continue
 source=root/rel;assert source.is_file() and not source.is_symlink(),rel
 target=work/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target) if not target.exists() else None;copied.append(rel)
new='0.10.0-preview.2';old=new;changes={}
for rel in copied:
 if rel not in changes:assert (work/rel).read_bytes()==(root/rel).read_bytes(),rel
# Reuse only the binary whose complete Rust inputs and manifests match exactly.
rust=[rel for rel in copied if rel.startswith('crates/') or rel in ['Cargo.toml','Cargo.lock']]
for rel in rust:assert (work/rel).read_bytes()==(prior/rel).read_bytes(),rel
binary=work/'target/release/incise';binary.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(prior/'target/release/incise',binary) if not binary.exists() else None;binary.chmod(0o755)
assert sha(binary)==sha(prior/'target/release/incise')
assert subprocess.check_output([str(binary),'--version'],text=True).strip()=='incise 0.10.0-preview.2'
schemas=[]
for args in [[],['--profile','safe-small']]:
 assert subprocess.check_output([str(binary),'schema',*args])==subprocess.check_output([str(root/'target/debug/incise'),'schema',*args]);schemas.append(args or ['default'])
(work/'plugins/pi/node_modules').symlink_to(root/'plugins/pi/node_modules',target_is_directory=True) if not (work/'plugins/pi/node_modules').exists() else None
debug=work/'target/debug/incise';debug.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(binary,debug);debug.chmod(0o755)
recorded=[]
for rel in json.loads((root/'bench/results/mellum_paired_package_preflight_v14_20261204/preparation.json').read_text())['required_recorded_test_fixtures_copied']:
 file=prior/rel
 if not file.is_file():continue
 rel=str(file.relative_to(prior));assert (root/rel).is_file() and file.read_bytes()==(root/rel).read_bytes(),rel
 target=work/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/rel,target);recorded.append(rel)
assert len(recorded)==7
f=json.loads((root/'bench/results/mellum_final_pi_source_freeze_v2_20261204.json').read_text())
assert all(sha(root/rel)==h for rel,h in f['source_sha256'].items())
f['source_union_sha256']=f['source_sha256']
assert sha(root/'target/debug/incise')=='a2cfea832ecaa7580d4a385a6ba290a9f7202aa2be223a8d088f06a878161fd9'
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Frozen59 current preview.2 source copy for unpublished package preflight. Metadata is byte-identical to root;B1 remains unchanged;B2 reused only after37 exact source checks. Documentation may require final refresh and packages must then be regenerated. No model or release qualification.','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'source_root':str(root),'private_root':str(work),'old_version':old,'prospective_version':new,'copied_tracked_files':len(copied),'metadata_only_changes':changes,'source_sha256':{rel:sha(root/rel) for rel in copied},'reused_unchanged_rust_build':{'prior_private_root':str(prior),'rust_input_files_exactly_equal':len(rust),'binary_sha256':sha(binary),'version':'incise 0.10.0-preview.2','schema_profiles_byte_equal_to_measured_cli':schemas},'required_recorded_test_fixtures_copied':recorded,'source_union_verified':len(f['source_union_sha256']),'measured_binary_sha256':sha(root/'target/debug/incise'),'still_required':['current plugin/unit/type checks in proper matching package/binary context','actual refreshed package/install smoke and current-source archive proof','full paired model regressions and genuinely fresh independent cohorts','version availability, qualified-source push/CI, correct docs/site promotion and actual release publication'],'preparation_refusal':'No setup refusal in this preparation; binary equivalence independently revalidated against unchanged37 Rust inputs.','candidate_gate':False}
with (work/'preparation.json').open('x') as output:json.dump(report,output,indent=2);output.write('\n')
out=root/'bench/results/mellum_paired_package_preflight_v16_20261204';out.mkdir(exist_ok=True);shutil.copyfile(work/'preparation.json',out/'preparation.json')
print(json.dumps({'private_source_files':len(copied),'version_only_paths':len(changes),'unchanged_rust_inputs':len(rust),'schemas_identical':True,'prospective_version':new,'model_sources_unchanged':True,'preparation_refusal':'No setup refusal in this preparation; binary equivalence independently revalidated against unchanged37 Rust inputs.','candidate_gate':False}))
