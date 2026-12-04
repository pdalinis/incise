from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v1');work.mkdir();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
tracked=subprocess.check_output(['git','ls-files','-z']).decode().split('\0');copied=[]
for relative in tracked:
 if not relative:continue
 selected=(relative.startswith(('crates/','plugins/','skills/','corpus/')) or (relative.startswith('bench/') and not relative.startswith('bench/results/')) or relative in ['Cargo.toml','Cargo.lock','LICENSE','README.md','AGENTS.md','.github/workflows/release.yml','.github/release-scope.json'])
 if not selected:continue
 source=root/relative;assert source.is_file() and not source.is_symlink(),relative
 target=work/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);copied.append(relative)
old,new='0.10.0-preview.1','0.10.0-preview.2'
versions=['Cargo.toml','Cargo.lock','crates/incise-cli/Cargo.toml','plugins/hermes/plugin.yaml','plugins/pi/package.json','plugins/pi/package-lock.json','.github/release-scope.json']+[str(p.relative_to(root)) for p in (root/'plugins/pi/native').glob('*/package.json')]
changes={}
for relative in versions:
 path=work/relative;before=path.read_text();assert old in before,relative;after=before.replace(old,new);path.write_text(after);assert after.replace(new,old)==before
 changes[relative]={'original_sha256':sha(root/relative),'private_sha256':sha(path),'replacements':before.count(old)}
for relative in copied:
 if relative not in changes:assert (work/relative).read_bytes()==(root/relative).read_bytes()
(work/'plugins/pi/node_modules').symlink_to(root/'plugins/pi/node_modules',target_is_directory=True)
frozen=json.loads((root/'bench/results/mellum_independent2_host_freeze_v5_20261204.json').read_text());assert all(sha(root/p)==v for p,v in frozen['source_union_sha256'].items());assert sha(frozen['binary'])==frozen['binary_sha256']
report={'scope':'Private unpublished paired-version packaging preflight only. Source workspace, model inputs and benchmark binary remain unchanged. Prospective version is not reserved/published and does not establish model qualification or a final RC.','at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'source_root':str(root),'private_root':str(work),'old_version':old,'prospective_version':new,'copied_tracked_files':len(copied),'metadata_only_changes':changes,'source_sha256':{p:sha(root/p) for p in copied if p.startswith(('crates/','plugins/','skills/'))},'frozen_source_union_verified':True,'frozen_binary_sha256':frozen['binary_sha256'],'candidate_gate':False}
with (work/'preparation.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print('private copy',work,'files',len(copied),'metadata-only version paths',len(changes))
