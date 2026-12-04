"""Build immutable local qualification artifacts from committed product sources."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile

ROOT=Path(__file__).resolve().parents[1]
HERMES_FILES=['__init__.py','plugin.yaml','README.md','runner.py','safety.py','safe_routed.py','relay_cap.py','tool_only.py',
    'request_policy.py','sensenova_check.py','check_skill.py','schema_cache.py','markdown_guard.py',
    'intent_values.py','workflow_inspection.py','workflow_verification.py','workflow_readback.py','prepared_report.py','fallback_check.py']


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree(directory):
    return {str(p.relative_to(directory)):sha(p) for p in sorted(Path(directory).rglob('*')) if p.is_file()}


def extract(archive,directory):
    directory.mkdir()
    with tarfile.open(archive) as tar:tar.extractall(directory,filter='data')


def build(output):
    output=Path(output).resolve();assert not output.exists(),'Never replace candidate artifacts'
    paths=['Cargo.toml','Cargo.lock','crates','plugins','.github/release-scope.json','bench/*.py','bench/*.ts','bench/*.mjs']
    dirty=subprocess.check_output(['git','status','--porcelain','--untracked-files=all','--',*paths],cwd=ROOT,text=True)
    assert not dirty,'Commit candidate runtime/evaluator sources before packaging:\n'+dirty
    scope=json.loads((ROOT/'.github/release-scope.json').read_text());version=scope['version']
    assert scope['publishNpm'] and scope['npmVersion']==version
    main=json.loads((ROOT/'plugins/pi/package.json').read_text());assert main['version']==version
    for p in (ROOT/'plugins/pi/native').glob('*/package.json'):
        native=json.loads(p.read_text());assert native['version']==version and main['optionalDependencies'][native['name']]==version
    binary=ROOT/'target/release/incise'
    assert subprocess.check_output([binary,'--version'],text=True).strip()=='incise '+version
    target=subprocess.check_output(['rustc','-vV'],text=True).split('host: ',1)[1].splitlines()[0]
    assert target in {'aarch64-apple-darwin','x86_64-apple-darwin','aarch64-unknown-linux-gnu','x86_64-unknown-linux-gnu'}
    output.mkdir(parents=True);archives=output/'archives';archives.mkdir();staging=output/'staging';staging.mkdir()
    cli=staging/'cli';cli.mkdir()
    for source,name in [(binary,'incise'),(ROOT/'README.md','README.md'),(ROOT/'LICENSE','LICENSE')]:shutil.copy2(source,cli/name)
    cli_archive=archives/f'incise-v{version}-{target}.tar.gz'
    with tarfile.open(cli_archive,'w:gz') as tar:
        for p in sorted(cli.iterdir()):tar.add(p,arcname=p.name)
    extract(cli_archive,output/'cli')
    hermes=staging/'incise';hermes.mkdir()
    for name in HERMES_FILES:shutil.copy2(ROOT/'plugins/hermes'/name,hermes/name)
    shutil.copy2(ROOT/'LICENSE',hermes/'LICENSE')
    skill=hermes/'skills/incise-check';(skill/'scripts').mkdir(parents=True)
    shutil.copy2(ROOT/'skills/incise-check/SKILL.md',skill/'SKILL.md')
    shutil.copy2(ROOT/'plugins/hermes/skills/incise-check/scripts/check.py',skill/'scripts/check.py')
    (hermes/'examples').mkdir();shutil.copy2(ROOT/'plugins/hermes/examples/sensenova-models.json',hermes/'examples/sensenova-models.json')
    hermes_archive=archives/f'incise-hermes-v{version}.tar.gz'
    with tarfile.open(hermes_archive,'w:gz') as tar:tar.add(hermes,arcname='incise')
    extract(hermes_archive,output/'hermes')
    env={**os.environ,'npm_config_cache':str(output/'npm-cache')}
    packed=json.loads(subprocess.check_output(['npm','pack','--offline','--ignore-scripts','--json','--pack-destination',str(archives)],
        cwd=ROOT/'plugins/pi',env=env,text=True))
    assert len(packed)==1 and Path(packed[0]['filename']).name==packed[0]['filename']
    pi_archive=archives/packed[0]['filename'];extract(pi_archive,output/'pi')
    native_dir={'aarch64-apple-darwin':'darwin-arm64','x86_64-apple-darwin':'darwin-x64',
        'aarch64-unknown-linux-gnu':'linux-arm64-gnu','x86_64-unknown-linux-gnu':'linux-x64-gnu'}[target]
    native=staging/'native';shutil.copytree(ROOT/'plugins/pi/native'/native_dir,native)
    (native/'bin').mkdir(exist_ok=True);shutil.copy2(binary,native/'bin/incise');shutil.copy2(ROOT/'LICENSE',native/'LICENSE')
    (native/'SHA256SUMS').write_text(sha(binary)+'  bin/incise\n')
    native_packed=json.loads(subprocess.check_output(['npm','pack','--offline','--ignore-scripts','--json','--pack-destination',str(archives)],
        cwd=native,env=env,text=True))
    assert len(native_packed)==1 and Path(native_packed[0]['filename']).name==native_packed[0]['filename']
    native_archive=archives/native_packed[0]['filename']
    required={'extension/index.ts','extension/intent-values.ts','extension/workflow-inspection.ts','examples/sensenova-models.json'}
    assert required<=set(tree(output/'pi/package'))
    assert tree(output/'hermes/incise')==tree(hermes)
    result={'release_version':version,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'built_utc':datetime.now(timezone.utc).isoformat(),'target':target,'platform':platform.platform(),
        'binary':str(output/'cli/incise'),'binary_sha256':sha(output/'cli/incise'),
        'cli_archive':str(cli_archive),'cli_archive_sha256':sha(cli_archive),
        'native_archive':str(native_archive),'native_archive_sha256':sha(native_archive),'hosts':{}}
    for host,package,archive in [('pi',output/'pi/package',pi_archive),('hermes',output/'hermes/incise',hermes_archive)]:
        result['hosts'][host]={'plugin_package':str(package),'package_sha256':tree(package),
            'plugin_archive':str(archive),'plugin_archive_sha256':sha(archive)}
    (output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    (archives/'SHA256SUMS').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(archives.iterdir()) if p.is_file()))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path)
    args=parser.parse_args();result=build(args.output);print(json.dumps({'manifest':str(args.output.resolve()/'manifest.json'),
        'version':result['release_version'],'target':result['target'],'binary_sha256':result['binary_sha256']},indent=2))
