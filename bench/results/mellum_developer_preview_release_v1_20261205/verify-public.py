"""Verify actual published metadata,source members,checksums and local native execution."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import datetime,hashlib,json,urllib.request,urllib.parse,subprocess,tarfile,os,sys
root=Path.cwd();out=Path(__file__).resolve().parent;version='0.10.0-preview.2';tag='v'+version;repo='pdalinis/incise';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();read=lambda p:json.loads(Path(p).read_text())
def get(url):return json.load(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'incise-developer-preview-verification'}),timeout=30))
def gh(path):return json.loads(subprocess.check_output(['gh','api',path],text=True))
before=read(out/'registry-before.json');npm={}
for name,old in before['npm'].items():
 d=get('https://registry.npmjs.org/'+urllib.parse.quote(name,safe='@'));v=d['versions'][version];assert d['dist-tags']['next']==version and d['dist-tags']['latest']==old['dist_tags']['latest'];assert v['version']==version;npm[name]={'dist_tags':d['dist-tags'],'tarball':v['dist']['tarball'],'integrity':v['dist'].get('integrity')}
 if name=='pi-incise':assert all(vv==version for vv in v['optionalDependencies'].values())
crates={}
for name in ['incise-core','incise-cli']:
 d=get('https://crates.io/api/v1/crates/'+name+'/'+version)['version'];assert d['num']==version and not d['yanked'];crates[name]={'version':d['num'],'yanked':d['yanked'],'checksum':d['checksum']}
for name,old in read(out/'crates-stable-before.json')['crates'].items():
 assert get('https://crates.io/api/v1/crates/'+name)['crate']['max_stable_version']==old['max_stable_version']
release=gh('repos/'+repo+'/releases/tags/'+tag);assert release['prerelease'] and not release['draft'] and 'not a qualified beta'in release['body'];latest=gh('repos/'+repo+'/releases/latest');assert latest['tag_name']==read(out/'github-before.json')['tag_name'];assets={a['name']:a for a in release['assets']};expected=['incise-'+tag+'-'+p+'.tar.gz' for p in ['aarch64-apple-darwin','x86_64-apple-darwin','aarch64-unknown-linux-gnu','x86_64-unknown-linux-gnu']]+['incise-hermes-'+tag+'.tar.gz','SHA256SUMS'];assert all(n in assets for n in expected)
work=Path('/private/tmp/incise-dev-preview-public-artifacts-20261205');work.mkdir(exist_ok=True)
for name in expected:
 if not (work/name).exists():subprocess.run(['gh','release','download',tag,'--repo',repo,'--dir',str(work),'--pattern',name],check=True)
checksums={}
for line in (work/'SHA256SUMS').read_text().splitlines():
 digest,name=line.split(None,1);name=name.lstrip('*');assert name in assets and sha(work/name)==digest;checksums[name]=digest
assert len(checksums)==5
arm=work/('incise-'+tag+'-aarch64-apple-darwin.tar.gz')
with tarfile.open(arm) as t:
 members=t.getmembers();assert all(not m.issym() and not m.islnk() and m.name in ['incise','README.md','LICENSE'] for m in members);binary=work/'incise';binary.write_bytes(t.extractfile('incise').read());binary.chmod(0o755)
assert subprocess.check_output([binary,'--version'],text=True).strip()=='incise '+version
for args in [[],['--profile','safe-small']]:assert subprocess.check_output([binary,'schema',*args])==subprocess.check_output(['/private/tmp/incise-dev-preview-verification-tools-20261205/incise','schema',*args])
with tarfile.open(work/('incise-hermes-'+tag+'.tar.gz')) as t:
 modules=[m for m in t.getmembers() if m.isfile() and m.name.endswith('.py') and m.name.count('/')==1];assert len(modules)==22
 for m in modules:assert t.extractfile(m).read()==(root/'plugins/hermes'/Path(m.name).name).read_bytes()
 assert t.extractfile('incise/README.md').read()==(root/'plugins/hermes/README.md').read_bytes()
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Actual published developer-preview registries and archives. This does not establish Mellum reliability.','version':version,'release_url':release['html_url'],'prerelease':True,'stable_github_release_unchanged':latest['tag_name'],'npm':npm,'crates':crates,'verified_archive_checksums':checksums,'published_arm64_binary':str(binary),'published_arm64_binary_sha256':sha(binary),'public_schema_bytes_match_local':True,'Hermes_public_archive_modules_match':22,'model_qualification_gate':False}
(out/'public-artifact-verification.json').write_text(json.dumps(r,indent=2)+'\n');print({'release':release['html_url'],'npm_packages':len(npm),'crates':len(crates),'verified_archives':len(checksums),'stable_defaults_unchanged':True})
