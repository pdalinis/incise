from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,platform,shutil,subprocess,tempfile
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v2');out=root/'bench/results/mellum_paired_package_preflight_v5_20261204';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=work/'target/release/incise';version='0.10.0-preview.2'
assert platform.system()=='Darwin' and platform.machine()=='arm64'
packdir=work/'dist/npm';packdir.mkdir(parents=True,exist_ok=True);cache=work/'npm-cache';npm=shutil.which('npm');node=shutil.which('node');assert npm and node
native=work/'plugins/pi/native/darwin-arm64';(native/'bin').mkdir();shutil.copyfile(binary,native/'bin/incise');(native/'bin/incise').chmod(0o755);shutil.copyfile(work/'LICENSE',native/'LICENSE');(native/'SHA256SUMS').write_text(sha(binary)+'  bin/incise\n')
metadata=json.loads((native/'package.json').read_text());mainmeta=json.loads((work/'plugins/pi/package.json').read_text());assert metadata['version']==mainmeta['version']==version and mainmeta['optionalDependencies'][metadata['name']]==version
records=[]
for name,folder in [('native',native),('main',work/'plugins/pi')]:
 args=[npm,'pack','--ignore-scripts','--json','--cache',str(cache),'--pack-destination',str(packdir)]
 run=subprocess.run(args,cwd=folder,capture_output=True,text=True);assert run.returncode==0,run.stdout+run.stderr
 data=json.loads(run.stdout)[0];assert data['version']==version;archive=packdir/data['filename'];assert archive.is_file()
 records.append({'kind':name,'path':str(archive),'sha256':sha(archive),'package_metadata':data})
assert any(f['path']=='examples/mellum-models.json' for f in records[1]['package_metadata']['files'])
install=Path(tempfile.mkdtemp(prefix='incise-mellum-installed-pi-v2-',dir='/private/tmp'));args=[npm,'install','--offline','--ignore-scripts','--no-audit','--no-fund','--cache',str(cache),'--prefix',str(install),records[0]['path'],records[1]['path']]
run=subprocess.run(args,cwd=install,capture_output=True,text=True)
(out/'native-install.log').write_text(run.stdout+run.stderr);assert run.returncode==0,run.stdout+run.stderr
# Neither a development Cargo root nor a PATH/environment override can satisfy this smoke.
assert not any((p/'Cargo.toml').exists() for p in [install,*install.parents])
env={k:v for k,v in os.environ.items() if not k.startswith(('INCISE_','MELLUM_','SENSENOVA_'))};env['PATH']='/usr/bin:/bin'
launcher=install/'node_modules'/mainmeta['name']/'bin/incise.js';assert launcher.is_file()
smoke=subprocess.run([node,str(launcher),'--version'],cwd=install,env=env,capture_output=True,text=True);assert smoke.returncode==0 and smoke.stdout.strip()=='incise '+version,smoke.stdout+smoke.stderr
installed_native=install/'node_modules'/metadata['name']/'bin/incise';assert sha(installed_native)==sha(binary)
proof={'at':datetime.now(timezone.utc).isoformat(),'scope':'Actual current private prospective version2 main/native npm packs and offline joint install on this Darwin arm64 Mac. No registry publication or all-platform qualification. Actual installed wrapper runs native binary with environment/PATH/development fallback unavailable.','packages':records,'native_optional_dependency_matches':True,'installed_native_sha256':sha(installed_native),'private_binary_sha256':sha(binary),'installed_cli_version':smoke.stdout.strip(),'installed_root':str(install),'no_development_cargo_ancestor':True,'path_limited_to_system_bins':True,'binary_override_environment_removed':True,'mellum_example_included':True,'main_pack_file_count':len(records[1]['package_metadata']['files']),'candidate_gate':False}
with (out/'pi-package-proof.json').open('x') as output:json.dump(proof,output,indent=2);output.write('\n')
shutil.copyfile(__file__,out/'pi-package-check.py')
for record in records:shutil.copyfile(record['path'],out/Path(record['path']).name)
print(json.dumps({'installed_cli_version':smoke.stdout.strip(),'main_files':proof['main_pack_file_count'],'offline_native_install':True,'no_source_or_path_fallback':True,'candidate_gate':False}))
