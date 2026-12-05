from pathlib import Path
import hashlib,json,os,subprocess,tempfile,datetime,shutil
root=Path.cwd();out=Path(__file__).resolve().parent;work=Path(tempfile.mkdtemp(prefix='incise-dev-preview-public-install-',dir='/private/tmp'));version='0.10.0-preview.2';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(argv,log,env=None):
 r=subprocess.run(argv,cwd=work,env=env,capture_output=True,text=True,timeout=240)
 with (out/log).open('x') as f:f.write(r.stdout+r.stderr)
 assert r.returncode==0,(log,r.returncode);return r.stdout
run(['npm','install','--prefix',str(work),'--ignore-scripts','--no-audit','--no-fund','--cache',str(work/'npm-cache'),'pi-incise@'+version,'@earendil-works/pi-coding-agent@1.7.0'],'public-npm-install-v3.log')
package=work/'node_modules/pi-incise';sdk=work/'node_modules/@earendil-works/pi-coding-agent/dist/index.js';assert json.loads((package/'package.json').read_text())['version']==version
for p in (root/'plugins/pi/extension').glob('*.ts'):assert (package/'extension'/p.name).read_bytes()==p.read_bytes()
script=work/'verify-installed.mjs';shutil.copyfile(root/'bench/results/mellum_paired_package_preflight_v8_20261204/verify-installed.mjs',script);env={k:v for k,v in os.environ.items() if not k.startswith(('INCISE_','MELLUM_','SENSENOVA_'))};env['PATH']='/usr/bin:/bin';selection=json.loads(run([shutil.which('node'),str(script),str(package)],'public-npm-resolver-v3.log',env));assert selection['selected']['source']=='package' and selection['version']=='incise '+version and selection['extensionImports'];binary=Path(selection['selected']['path'])
public=json.loads((out/'github-artifact-verification.json').read_text());assert sha(binary)==public['published_arm64_binary_sha256']
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Real public registry installation,matching measured SDK1.7,all extension module bytes,and packaged native resolver with empty PATH/no development overrides. No model inference.','install_root':str(work),'installed_package':str(package),'installed_sdk':str(sdk),'resolver':selection,'binary_sha256':sha(binary),'actual_model_calls':0,'model_qualification_gate':False};(out/'public-install-verification.json').write_text(json.dumps(r,indent=2)+'\n');print({'public_install':True,'native_source':'package','extension_imported':True})
