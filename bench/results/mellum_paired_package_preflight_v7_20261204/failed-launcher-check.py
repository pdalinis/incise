from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,tarfile,tempfile
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v2');out=root/'bench/results/mellum_paired_package_preflight_v7_20261204';out.mkdir();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=work/'target/release/incise';version='0.10.0-preview.2';npm=shutil.which('npm');node=shutil.which('node');cache=work/'npm-cache';records=[]
for kind,path in [('native',work/'dist/npm/pdalinis-pi-incise-darwin-arm64-0.10.0-preview.2.tgz'),('main',work/'dist/npm/pi-incise-0.10.0-preview.2.tgz')]:
 with tarfile.open(path) as archive:
  metadata=json.load(archive.extractfile('package/package.json'));members=[m for m in archive.getmembers() if m.isfile()]
  assert metadata['version']==version
  if kind=='main':assert any(m.name=='package/examples/mellum-models.json' for m in members)
  if kind=='native':assert hashlib.sha256(archive.extractfile('package/bin/incise').read()).hexdigest()==sha(binary)
 records.append({'kind':kind,'path':str(path),'sha256':sha(path),'name':metadata['name'],'version':metadata['version'],'file_count':len(members)})
seed=work/'dist/dependency-seed';seed.mkdir(exist_ok=True);dependency=root/'plugins/pi/node_modules/typebox';depmeta=json.loads((dependency/'package.json').read_text())
run=subprocess.run([npm,'pack','--ignore-scripts','--json','--cache',str(cache),'--pack-destination',str(seed)],cwd=dependency,capture_output=True,text=True);assert run.returncode==0,run.stdout+run.stderr
dep=seed/json.loads(run.stdout)[0]['filename'];assert dep.is_file()
install=Path(tempfile.mkdtemp(prefix='incise-mellum-installed-pi-v4-',dir='/private/tmp'));args=[npm,'install','--ignore-scripts','--no-audit','--no-fund','--cache',str(cache),'--prefix',str(install),str(dep),records[0]['path'],records[1]['path'],'@earendil-works/pi-coding-agent@1.7.0']
run=subprocess.run(args,cwd=install,capture_output=True,text=True);(out/'native-install.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stdout+run.stderr
assert not any((p/'Cargo.toml').exists() for p in [install,*install.parents])
env={k:v for k,v in os.environ.items() if not k.startswith(('INCISE_','MELLUM_','SENSENOVA_'))};env['PATH']='/usr/bin:/bin'
launcher=install/'node_modules'/records[1]['name']/'bin/incise.js';smoke=subprocess.run([node,str(launcher),'--version'],cwd=install,env=env,capture_output=True,text=True);assert smoke.returncode==0 and smoke.stdout.strip()=='incise '+version,smoke.stdout+smoke.stderr
native=install/'node_modules'/records[0]['name']/'bin/incise';assert sha(native)==sha(binary)
installed_sdk=install/'node_modules/@earendil-works/pi-coding-agent'
assert json.loads((installed_sdk/'package.json').read_text())['version']=='1.7.0'
assert sha(installed_sdk/'dist/index.js')==sha(root/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js')
proof={'tested_sdk_version':'1.7.0','installed_sdk_entry_sha256':sha(installed_sdk/'dist/index.js'),'installed_sdk_entry_matches_measured':True,'at':datetime.now(timezone.utc).isoformat(),'scope':'Current unpublished private main/native npm packs with successful normal joint install with the tested SDK peer pinned at1.7.0 on Darwin arm64. TypeBox is supplied from the already installed locked package; SDK1.7.0 and its dependencies are fetched normally from the public registry. No registry publication or all-platform qualification.','packages':records,'peer_seed':{'name':depmeta['name'],'version':depmeta['version'],'tarball_sha256':sha(dep),'source_package_sha256':sha(dependency/'package.json')},'installed_root':str(install),'installed_cli_version':smoke.stdout.strip(),'installed_native_sha256':sha(native),'private_binary_sha256':sha(binary),'no_development_cargo_ancestor':True,'path_limited_to_system_bins':True,'binary_override_environment_removed':True,'mellum_example_included':True,'previous_failed_offline_installs':['bench/results/mellum_paired_package_preflight_v5_20261204/native-install.log','bench/results/mellum_paired_package_preflight_v6_20261204/native-install.log'],'previous_failure':'Fresh cache lacked framework peer metadata; normal registry peer resolution is tested explicitly instead. Main/native archives and all production sources unchanged.','candidate_gate':False}
with (out/'pi-package-proof.json').open('x') as output:json.dump(proof,output,indent=2);output.write('\n')
shutil.copyfile(__file__,out/'pi-package-check.py')
for record in records:shutil.copyfile(record['path'],out/Path(record['path']).name)
print(json.dumps({'installed_cli_version':smoke.stdout.strip(),'main_files':records[1]['file_count'],'normal_native_install':True,'no_source_or_path_fallback':True,'peer_seed':depmeta['name']+'@'+depmeta['version'],'candidate_gate':False}))
