from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,tarfile
root=Path.cwd();work=Path('/private/tmp/incise-mellum-paired-package-preflight-v2');out=root/'bench/results/mellum_paired_package_preflight_v8_20261204';out.mkdir();install=Path('/private/tmp/incise-mellum-installed-pi-v4-e77xxv83');package=install/'node_modules/pi-incise';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();meta=json.loads((package/'package.json').read_text());assert meta['version']=='0.10.0-preview.2' and meta['pi']['extensions']==['./extension/index.ts'] and 'bin' not in meta
sdk=install/'node_modules/@earendil-works/pi-coding-agent';assert json.loads((sdk/'package.json').read_text())['version']=='1.7.0';assert sha(sdk/'dist/index.js')==sha(root/'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js')
script=install/'verify-incise.mjs';script.write_text('''import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {pathToFileURL} from "node:url";
const root=process.argv[2];
const hostLoader=new URL("./core/extensions/jiti-loader.js",import.meta.resolve("@earendil-works/pi-coding-agent"));
const {createJiti}=await import(hostLoader.href);
const loader=createJiti(hostLoader.href,{moduleCache:false});
const binary=await loader.import(pathToFileURL(join(root,"extension/binary.ts")).href);
const extension=await loader.import(pathToFileURL(join(root,"extension/index.ts")).href);
assert.equal(typeof (extension.default ?? extension),"function");
const selected=binary.resolveBinary({env:{PATH:""},startDirectory:process.cwd()});
assert(selected);assert.equal(selected.source,"package");
assert(selected.path.startsWith(join(process.cwd(),"node_modules")));
const version=execFileSync(selected.path,["--version"],{encoding:"utf8"}).trim();
assert.equal(version,"incise 0.10.0-preview.2");
console.log(JSON.stringify({selected,version,extensionImports:true,sha256:createHash("sha256").update(readFileSync(selected.path)).digest("hex")}));
''')
env={k:v for k,v in os.environ.items() if not k.startswith(('INCISE_','MELLUM_','SENSENOVA_'))};env['PATH']='/usr/bin:/bin'
r=subprocess.run([shutil.which('node'),str(script),str(package)],cwd=install,env=env,capture_output=True,text=True);(out/'resolver-smoke.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stdout+r.stderr
result=json.loads(r.stdout);binary=Path(result['selected']['path']);assert sha(binary)==sha(work/'target/release/incise')
assert not any((p/'Cargo.toml').exists() for p in [install,*install.parents])
# Minimal new root, then actual guarded semantic edits and checker receipts.
document=install/'smoke.md';document.write_text('# Package smoke\n')
def invoke(*args):return json.loads(subprocess.check_output([str(binary),*args],text=True))
outline=invoke('outline',str(document),'--json');first=invoke('section-append',str(document),'--args',json.dumps({'section':{'heading':'Package smoke'},'text':'- [ ] preserve $(literal)\n- [ ] finish item'}),'--if-match',outline['hash'],'--json');check1=invoke('check',str(document),'--json');assert check1['status']=='clean' and check1['hash']==first['hash']
lists=invoke('lists',str(document),'--json');second=invoke('list-set-checked',str(document),'--args',json.dumps({'list':{'heading':'Package smoke','ordinal':0},'match':'finish item','checked':True}),'--if-match',lists['hash'],'--json');check2=invoke('check',str(document),'--json');assert check2['status']=='clean' and check2['hash']==second['hash']
assert document.read_text()=='# Package smoke\n\n- [ ] preserve $(literal)\n- [x] finish item\n'
records=[]
for kind,p in [('main',work/'dist/npm/pi-incise-0.10.0-preview.2.tgz'),('native',work/'dist/npm/pdalinis-pi-incise-darwin-arm64-0.10.0-preview.2.tgz')]:
 with tarfile.open(p) as archive:
  members=[m for m in archive.getmembers() if m.isfile()];pkg=json.load(archive.extractfile('package/package.json'));assert pkg['version']==meta['version']
  if kind=='main':assert any(m.name=='package/examples/mellum-models.json' for m in members)
 records.append({'kind':kind,'name':pkg['name'],'path':str(p),'sha256':sha(p),'files':len(members)})
 shutil.copyfile(p,out/p.name)
proof={'at':datetime.now(timezone.utc).isoformat(),'scope':'Current actual main/native npm archives and successful normal install with tested SDK1.7.0 peer. Installed extension and resolver imported through the installed SDK jiti loader; actual native package chosen with PATH empty and no override/development fallback, then guarded semantic edits and clean final-hash checks. No registry publication or all-platform/model qualification.','packages':records,'resolver':result,'installed_sdk_version':'1.7.0','installed_sdk_entry_matches_measured':True,'installed_sdk_entry_sha256':sha(sdk/'dist/index.js'),'installed_root':str(install),'no_development_cargo_ancestor':True,'normal_install_log':'bench/results/mellum_paired_package_preflight_v7_20261204/native-install.log','guarded_edit_receipts':[{'inspection':outline,'mutation':first,'check':check1},{'inspection':lists,'mutation':second,'check':check2}],'whole_document_exact':True,'mellum_example_included':True,'retained_setup_failures':['v5 fresh cache lacked TypeBox peer','v6 fresh cache lacked Pi SDK peer','v7 install succeeded but smoke script assumed nonexistent bin/incise.js; resolver is the documented interface'],'candidate_gate':False}
with (out/'pi-package-proof.json').open('x') as output:json.dump(proof,output,indent=2);output.write('\n')
shutil.copyfile(__file__,out/'verify.py');shutil.copyfile(script,out/'verify-installed.mjs')
print(json.dumps({'package_files':records[0]['files'],'native_source':result['selected']['source'],'installed_cli_version':result['version'],'sdk':'1.7.0','extension_imported':True,'guarded_edits_and_clean_checks':2,'candidate_gate':False}))
