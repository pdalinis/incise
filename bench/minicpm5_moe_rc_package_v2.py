#!/usr/bin/env python3
"""Build reviewable local RC archives, without publishing or global installs."""
import argparse,hashlib,json,os,platform,shutil,subprocess,tarfile,tempfile,textwrap
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main(qualification):
 version=json.loads((ROOT/'plugins/pi/package.json').read_text())['version']
 assert version=='0.10.0-rc.1'
 report=json.loads(qualification.read_text())
 assert report['qualified_release_candidate'] is True and report['version']==version
 for name,expected in report['source_sha256'].items():assert digest(ROOT/name)==expected,name
 binary=ROOT/'target/release/incise'
 assert digest(binary)==report['binary_sha256']
 assert subprocess.check_output([str(binary),'--version'],text=True).strip()=='incise '+version
 out=Path(tempfile.mkdtemp(prefix='incise-'+version+'-artifacts-')).resolve()
 shutil.copy2(qualification,out/'qualification.json')
 scratch=out/'staging-source';scratch.mkdir()
 for name in ['plugins','skills','LICENSE']:(scratch/name).symlink_to(ROOT/name)
 workflow=(ROOT/'.github/workflows/release.yml').read_text()
 start=workflow.index('      - name: Create Hermes plugin archive')
 block=workflow[start:].split('        run: |\n',1)[1].split('\n      - name:',1)[0]
 script=textwrap.dedent(block)
 subprocess.run(['bash','-eu','-c',script],cwd=scratch,env={**os.environ,'GITHUB_REF_NAME':'v'+version},check=True)
 for archive in (scratch/'dist').glob('*.tar.gz'):shutil.copy2(archive,out/archive.name)
 hermes=out/f'incise-hermes-v{version}.tar.gz'
 with tarfile.open(hermes) as archive:
  assert 'incise/examples/minicpm5-moe-models.json' in archive.getnames()
  assert json.load(archive.extractfile('incise/examples/minicpm5-moe-models.json'))['model']['default']=='MiniCPM5-15B-A2.5B'
 def pack(source):
  data=json.loads(subprocess.check_output(['npm','pack','--offline','--ignore-scripts','--json','--pack-destination',str(out)],cwd=source,env={**os.environ,'npm_config_cache':str(out/'npm-cache')},text=True))
  return out/data[0]['filename']
 main_archive=pack(ROOT/'plugins/pi')
 with tarfile.open(main_archive) as archive:assert 'package/examples/minicpm5-moe-models.json' in archive.getnames()
 assert platform.system()=='Darwin' and platform.machine()=='arm64','Local native artifact currently targets this host only; other targets require CI.'
 native=out/'native';shutil.copytree(ROOT/'plugins/pi/native/darwin-arm64',native)
 (native/'bin').mkdir(exist_ok=True);shutil.copy2(binary,native/'bin/incise');shutil.copy2(ROOT/'LICENSE',native/'LICENSE')
 (native/'SHA256SUMS').write_text(digest(binary)+'  bin/incise\n');pack(native)
 with tarfile.open(out/f'incise-v{version}-aarch64-apple-darwin.tar.gz','w:gz') as archive:
  for source,name in [(binary,'incise'),(ROOT/'LICENSE','LICENSE'),(ROOT/'README.md','README.md')]:archive.add(source,arcname=name)
 archives=sorted([*out.glob('*.tgz'),*out.glob('*.tar.gz')])
 manifest={'version':version,'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'qualified':True,'qualification_report':'qualification.json','qualification_report_sha256':digest(qualification),'platform':'aarch64-apple-darwin','binary_sha256':digest(binary),'archives':{p.name:digest(p) for p in archives}}
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 (out/'SHA256SUMS').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in [*archives,out/'qualification.json']))
 print(out)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('qualification',type=Path);args=parser.parse_args();main(args.qualification)
