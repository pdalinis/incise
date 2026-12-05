from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,shutil,subprocess
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v5');work.mkdir(exist_ok=True);prior=Path('/private/tmp/incise-mellum-paired-package-preflight-v4');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
tracked=subprocess.check_output(['git','ls-files','-z'],text=True).split('\0');copied=[]
for rel in tracked:
 if not rel:continue
 selected=(rel.startswith(('crates/','plugins/','skills/','corpus/')) or rel.startswith('bench/') and not rel.startswith('bench/results/') or rel in ['Cargo.toml','Cargo.lock','LICENSE','README.md','AGENTS.md','REQUIREMENTS.md','CONTRIBUTING.md','.github/workflows/release.yml','.github/release-scope.json'])
 if not selected:continue
 source=root/rel;assert source.is_file() and not source.is_symlink(),rel
 target=work/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target) if not target.exists() else None;copied.append(rel)
old,new='0.10.0-preview.1','0.10.0-preview.2'
versions=['Cargo.toml','Cargo.lock','crates/incise-cli/Cargo.toml','plugins/hermes/plugin.yaml','plugins/pi/package.json','plugins/pi/package-lock.json','.github/release-scope.json']+[str(p.relative_to(root)) for p in (root/'plugins/pi/native').glob('*/package.json')];assert len(versions)==11
changes={}
for rel in versions:
 p=work/rel;before=(root/rel).read_text();assert old in before;after=before.replace(old,new);assert p.read_text() in [before,after];p.write_text(after) if p.read_text()==before else None;assert after.replace(new,old)==before
 changes[rel]={'original_sha256':sha(root/rel),'private_sha256':sha(p),'replacements':before.count(old)}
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
for rel in json.loads((root/'bench/results/mellum_paired_package_preflight_v10_20261204/preparation.json').read_text())['required_recorded_test_fixtures_copied']:
 file=prior/rel
 if not file.is_file():continue
 rel=str(file.relative_to(prior));assert (root/rel).is_file() and file.read_bytes()==(root/rel).read_bytes(),rel
 target=work/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/rel,target);recorded.append(rel)
assert len(recorded)==7
f=json.loads((root/'bench/results/mellum_independent4_construction_v1_20261204/qualification-freeze.json').read_text())
for rel,h in f['source_union_sha256'].items():assert sha(root/rel)==h,rel
f['binary_sha256']=json.loads((root/'bench/results/mellum_combined_host_freeze_v3_20261204/freeze.json').read_text())['binary_sha256']
assert sha(root/'target/debug/incise')==f['binary_sha256']
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Refreshed private unpublished packaging source copy only, at current Hermes/Pi fixes. Root source and measured CLI remain preview.1. Prospective preview.2 is not reserved, applied or published; this preparation is not model/RC qualification or a new Rust build/test result.','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'source_root':str(root),'private_root':str(work),'old_version':old,'prospective_version':new,'copied_tracked_files':len(copied),'metadata_only_changes':changes,'source_sha256':{rel:sha(root/rel) for rel in copied},'reused_unchanged_rust_build':{'prior_private_root':str(prior),'rust_input_files_exactly_equal':len(rust),'binary_sha256':sha(binary),'version':'incise 0.10.0-preview.2','schema_profiles_byte_equal_to_measured_cli':schemas},'required_recorded_test_fixtures_copied':recorded,'source_union_verified':len(f['source_union_sha256']),'measured_binary_sha256':sha(root/'target/debug/incise'),'still_required':['current plugin/unit/type checks in proper matching package/binary context','actual refreshed package/install smoke and current-source archive proof','full paired model regressions and genuinely fresh independent cohorts','version availability, qualified-source push/CI, correct docs/site promotion and actual release publication'],'preparation_refusal':'Initial preparation stopped before writing a report because the supplementary freeze omits a binary key. Reused the explicit base-freeze binary pin and revalidated every copied input and version-only path before continuing.','candidate_gate':False}
with (work/'preparation.json').open('x') as output:json.dump(report,output,indent=2);output.write('\n')
out=root/'bench/results/mellum_paired_package_preflight_v11_20261204';out.mkdir();shutil.copyfile(work/'preparation.json',out/'preparation.json');shutil.copyfile(__file__,out/'prepare.py')
print(json.dumps({'private_source_files':len(copied),'version_only_paths':len(changes),'unchanged_rust_inputs':len(rust),'schemas_identical':True,'prospective_version':new,'model_sources_unchanged':True,'preparation_refusal':'Initial preparation stopped before writing a report because the supplementary freeze omits a binary key. Reused the explicit base-freeze binary pin and revalidated every copied input and version-only path before continuing.','candidate_gate':False}))
