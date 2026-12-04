from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys,tarfile,tempfile
import yaml
root=Path.cwd();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();frozen=json.loads((root/'bench/results/mellum_independent2_host_freeze_v3_20261204.json').read_text())
for p,h in frozen['source_union_sha256'].items():assert sha(root/p)==h,p
workflow=root/'.github/workflows/release.yml';parsed=yaml.safe_load(workflow.read_text());job=parsed['jobs']['package-hermes'];steps={s.get('name'):s for s in job['steps']}
work=Path(tempfile.mkdtemp(prefix='incise-mellum-package-v2-',dir='/private/tmp'))
for p in ['plugins','skills','LICENSE']:(work/p).symlink_to(root/p,target_is_directory=(root/p).is_dir())
env=dict(os.environ,COPYFILE_DISABLE='1',GITHUB_REF_NAME='development-mellum-package-v2')
results=[]
for name in ['Create Hermes plugin archive','Verify Hermes plugin archive']:
 run=subprocess.run(['bash','-e','-c',steps[name]['run']],cwd=work,env=env,capture_output=True,text=True,check=True);results.append({'step':name,'exit':run.returncode})
archive=work/'dist/incise-hermes-development-mellum-package-v2.tar.gz';unpack=work/'unpacked';unpack.mkdir();modules=[]
with tarfile.open(archive) as tar:
 members=tar.getmembers();assert all(m.name=='incise' or m.name.startswith('incise/') for m in members)
 assert not any('/._' in m.name or m.issym() or m.islnk() for m in members)
 tar.extractall(unpack,filter='data')
 for m in members:
  if m.isfile() and m.name.endswith('.py') and m.name.count('/')==1:
   modules.append(m.name.split('/')[-1]);assert (unpack/m.name).read_bytes()==(root/'plugins/hermes'/modules[-1]).read_bytes()
 assert (unpack/'incise/examples/mellum-models.json').read_bytes()==(root/'plugins/hermes/examples/mellum-models.json').read_bytes()
code='import importlib,sys;sys.path.insert(0,sys.argv[1]);'+''.join('importlib.import_module('+repr('incise'+('.'+m[:-3] if m!='__init__.py' else ''))+');' for m in sorted(modules))
subprocess.run([sys.executable,'-c',code,str(unpack)],capture_output=True,text=True,check=True)
pack=subprocess.run(['npm','pack','--dry-run','--json','--ignore-scripts','--cache',str(work/'npm-cache')],cwd=root/'plugins/pi',capture_output=True,text=True,check=True);manifest=json.loads(pack.stdout)[0];paths={f['path'] for f in manifest['files']};assert 'examples/mellum-models.json' in paths and 'examples/sensenova-models.json' in paths
for host,filename in [('pi','pi-models.json'),('hermes','hermes-models.json')]:assert (root/'plugins'/host/'examples/mellum-models.json').read_bytes()==(root/'target/release-prep/mellum'/filename).read_bytes()
for p,h in frozen['source_union_sha256'].items():assert sha(root/p)==h,p
report={'scope':'Actual release-workflow Hermes create/verify recipe, extracted-module imports and actual npm dry-run manifest. Development version only; not final paired RC package/install proof or model qualification. Provider examples copied byte-for-byte from retained wire-validated drafts; launch controls still required. No measured runtime source, binary or model inputs changed.','benchmark_impact':'No model-facing effect; packaging/example inclusion only.','release_workflow_sha256':sha(workflow),'recipe_steps':results,'hermes_archive_sha256':sha(archive),'hermes_modules':sorted(modules),'hermes_module_count':len(modules),'hermes_mellum_example_included':True,'pi_npm_file_count':len(paths),'pi_mellum_example_included':True,'both_host_frozen_sources_unchanged':len(frozen['source_union_sha256']),'source_sha256':{str(p.relative_to(root)):sha(p) for p in [root/'plugins/pi/examples/mellum-models.json',root/'plugins/hermes/examples/mellum-models.json',root/'plugins/pi/test/pack-check.ts']},'candidate_gate':False}
out=root/'bench/results/mellum_release_provider_examples_v1_20261204.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['source_sha256','hermes_modules']},indent=2))
