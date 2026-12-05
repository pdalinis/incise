from pathlib import Path
import hashlib,importlib,json,os,subprocess,sys,tarfile
import yaml
root=Path('/Users/peter/projects/fastmd');work=Path('/private/tmp/incise-mellum-paired-package-preflight-v1');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
prep=json.loads((work/'preparation.json').read_text());workflow=work/'.github/workflows/release.yml';steps={s.get('name'):s for s in yaml.safe_load(workflow.read_text())['jobs']['package-hermes']['steps']}
env=dict(os.environ,COPYFILE_DISABLE='1',GITHUB_REF_NAME='v0.10.0-preview.2');runs=[]
for name in ['Create Hermes plugin archive','Verify Hermes plugin archive']:
 run=subprocess.run(['bash','-e','-c',steps[name]['run']],cwd=work,env=env,capture_output=True,text=True,check=True);runs.append({'step':name,'exit':run.returncode})
archive=work/'dist/incise-hermes-v0.10.0-preview.2.tar.gz';unpack=work/'hermes-installed';unpack.mkdir();modules=[]
with tarfile.open(archive) as tar:
 members=tar.getmembers();assert all(m.name=='incise' or m.name.startswith('incise/') for m in members);assert not any('/._' in m.name or m.issym() or m.islnk() for m in members);tar.extractall(unpack,filter='data')
 for m in members:
  if m.isfile() and m.name.endswith('.py') and m.name.count('/')==1:
   name=m.name.split('/')[-1];modules.append(name);assert (unpack/m.name).read_bytes()==(root/'plugins/hermes'/name).read_bytes()
 assert (unpack/'incise/examples/mellum-models.json').read_bytes()==(root/'plugins/hermes/examples/mellum-models.json').read_bytes()
version=yaml.safe_load((unpack/'incise/plugin.yaml').read_text())['version'];assert version==prep['prospective_version']
binary=work/'target/release/incise';assert subprocess.check_output([binary,'--version'],text=True).strip()=='incise '+version
os.environ.update(INCISE_BIN=str(binary),INCISE_PROFILE='safe-routed');sys.path.insert(0,str(unpack))
for name in sorted(modules):importlib.import_module('incise'+('.'+name[:-3] if name!='__init__.py' else ''))
from incise import runner,schema_cache
assert runner.available() is None;tools=schema_cache.edit_tools();names={t['name'] for t in tools};assert {'table_edit','frontmatter_edit','section_edit','list_edit'}<=names,names
schemas={}
for profile in ['measured','safe-small']:
 args=['schema','--profile',profile];measured=subprocess.check_output([root/'target/debug/incise',*args]);release=subprocess.check_output([binary,*args]);assert measured==release
 schemas[profile]={'sha256':hashlib.sha256(release).hexdigest(),'bytes':len(release),'equal_to_measured_binary':True}
report={'scope':'Unpublished private prospective paired-version package preflight, not final RC or model qualification. Current checkout and measured binary remain unchanged.','prospective_version':version,'hermes_archive_sha256':sha(archive),'hermes_module_count':len(modules),'hermes_modules':sorted(modules),'hermes_recipe_steps':runs,'archive_members_verified':True,'mellum_example_included':True,'packaged_plugin_schema_bootstrap_tools':sorted(names),'release_binary_sha256':sha(binary),'release_cli_version':subprocess.check_output([binary,'--version'],text=True).strip(),'schema_equivalence':schemas,'release_workflow_sha256':sha(workflow),'candidate_gate':False}
with (work/'hermes-package-proof.json').open('x') as out:json.dump(report,out,indent=2);out.write('\n')
print('private Hermes archive',len(modules),'modules; schema bootstrap',len(names),'tools; both CLI schema profiles byte-identical to measured binary')
