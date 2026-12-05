from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,tarfile,tempfile
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v10');out=root/'bench/results/mellum_paired_package_preflight_v16_20261204';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();binary=work/'target/release/incise';version='0.10.0-preview.2';cache=work/'npm-cache';npm=shutil.which('npm');node=shutil.which('node')
def run(args,cwd,log):
 r=subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=180)
 with (out/log).open('x') as f:f.write(r.stdout+r.stderr)
 assert r.returncode==0,log
 return r.stdout
archives=work/'dist/npm';archives.mkdir(parents=True,exist_ok=True)
native=work/'native-staging';shutil.copytree(work/'plugins/pi/native/darwin-arm64',native);(native/'bin').mkdir(exist_ok=True);shutil.copyfile(binary,native/'bin/incise');(native/'bin/incise').chmod(0o755);shutil.copyfile(work/'plugins/pi/LICENSE',native/'LICENSE');(native/'SHA256SUMS').write_text(sha(binary)+'  bin/incise\n')
records=[]
for kind,source in [('native',native),('main',work/'plugins/pi')]:
 data=json.loads(run([npm,'pack','--ignore-scripts','--json','--cache',str(cache),'--pack-destination',str(archives)],source,'pack-'+kind+'.log'))
 archive=archives/data[0]['filename'];records.append({'kind':kind,'path':str(archive),'sha256':sha(archive),'files':len(data[0]['files'])})
seed=work/'dist/dependency-seed';seed.mkdir();typebox=root/'plugins/pi/node_modules/typebox';typemeta=json.loads((typebox/'package.json').read_text());data=json.loads(run([npm,'pack','--ignore-scripts','--json','--cache',str(cache),'--pack-destination',str(seed)],typebox,'pack-typebox.log'));dep=seed/data[0]['filename']
install=Path(tempfile.mkdtemp(prefix='incise-mellum-installed-pi-v16-',dir='/private/tmp'))
run([npm,'install','--ignore-scripts','--no-audit','--no-fund','--cache',str(cache),'--prefix',str(install),str(dep),records[0]['path'],records[1]['path'],'@earendil-works/pi-coding-agent@1.7.0'],install,'native-install.log')
package=install/'node_modules/pi-incise';sdk=install/'node_modules/@earendil-works/pi-coding-agent';assert json.loads((sdk/'package.json').read_text())['version']=='1.7.0';assert sha(sdk/'dist/index.js')==sha(root/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js')
verified=[]
for rec in records:
 with tarfile.open(rec['path']) as tar:
  pkg=json.load(tar.extractfile('package/package.json'));assert pkg['version']==version;rec['name']=pkg['name']
  installed=install/'node_modules'/pkg['name']
  for member in tar.getmembers():
   if not member.isfile():continue
   relative=Path(member.name).relative_to('package');data=tar.extractfile(member).read();assert (installed/relative).read_bytes()==data
   if rec['kind']=='main':assert (work/'plugins/pi'/relative).read_bytes()==data
   elif str(relative)=='bin/incise':assert hashlib.sha256(data).hexdigest()==sha(binary)
   verified.append({'package':pkg['name'],'path':str(relative),'sha256':hashlib.sha256(data).hexdigest()})
 shutil.copyfile(rec['path'],out/Path(rec['path']).name)
script=install/'verify-installed.mjs';shutil.copyfile(root/'bench/results/mellum_paired_package_preflight_v8_20261204/verify-installed.mjs',script)
env={k:v for k,v in os.environ.items() if not k.startswith(('INCISE_','MELLUM_','SENSENOVA_'))};env['PATH']='/usr/bin:/bin'
r=subprocess.run([node,str(script),str(package)],cwd=install,env=env,capture_output=True,text=True,timeout=60)
with (out/'resolver-smoke.log').open('x') as f:f.write(r.stdout+r.stderr)
assert r.returncode==0,'resolver-smoke.log';selection=json.loads(r.stdout);assert selection['sha256']==sha(binary)
assert not any((p/'Cargo.toml').exists() for p in [install,*install.parents])
report={'at':datetime.now(timezone.utc).isoformat(),'scope':'Current-source unpublished prospective version2 actual main/native npm archives and normal peer installation. Installed full extension and resolver imported through actual SDK1.7 Jiti; package native binary chosen with empty PATH and no overrides/development fallback. No model or release qualification.','private_root':str(work),'installed_root':str(install),'installed_package':str(package),'installed_sdk':str(sdk/'dist/index.js'),'packages':records,'archive_and_installed_files_byte_verified':verified,'sdk_version':'1.7.0','sdk_entry_matches_measured':True,'sdk_entry_sha256':sha(sdk/'dist/index.js'),'typebox_seed':{'version':typemeta['version'],'sha256':sha(dep)},'resolver':selection,'no_development_cargo_ancestor':True,'install_scripts_disabled':True,'actual_model_calls':0,'candidate_gate':False}
with (out/'pi-package-proof.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'installed_root':str(install),'verified_files':len(verified),'extension_imported':selection['extensionImports'],'native_source':selection['selected']['source']}))
