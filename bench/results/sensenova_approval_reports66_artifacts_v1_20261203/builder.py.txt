"""Build approval-report candidate66 with exact unchanged CLI/Pi/native archives."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

from sensenova_candidate_packages_v2 import ROOT, HERMES_FILES as PREVIOUS_HERMES_FILES, extract, sha, tree

HERMES_FILES = [*PREVIOUS_HERMES_FILES, 'prepared_scope.py']


def build(previous_manifest, output):
    previous_manifest = Path(previous_manifest).resolve()
    assert sha(previous_manifest) == '2c4c35cc70acb8aa079c1826b8c8fcef421305d8be3be1ed304a9a0bc5db77ee', 'Require exact65 manifest'
    previous = json.loads(previous_manifest.read_text())
    assert previous['source_commit'] == '295bf00a0add516a633409ca529293284359738f'
    engineering = json.loads((ROOT / 'bench/results/sensenova_approval_reports66_engineering_v1_20261203/result.json').read_text())
    assert engineering['decision'] == 'PASS candidate66 engineering checks only'
    for path, digest in engineering['source_sha256'].items():
        assert sha(ROOT / path) == digest, ('Unreviewed candidate66 source change', path)
    unchanged = ['Cargo.toml', 'Cargo.lock', 'crates', 'plugins/pi', 'LICENSE',
                 'skills', '.github/release-scope.json', '.github/workflows/release.yml']
    assert not subprocess.check_output(['git', 'diff', '--name-only', previous['source_commit'],
                                       'HEAD', '--', *unchanged], cwd=ROOT, text=True)
    for seed in [307, 331, 353]:
        plan = json.loads((ROOT / f'bench/sensenova_pi_candidate010_documented_full56_s{seed}_v54_v1_20261203_plan.json').read_text())
        assert plan['package_sha256'] == previous['hosts']['pi']['package_sha256']
        assert tree(plan['plugin_package']) == plan['package_sha256']
    output = Path(output).resolve()
    assert not output.exists(), 'Never replace candidate artifacts'
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=all', '--',
        'Cargo.toml', 'Cargo.lock', 'crates', 'plugins', '.github/release-scope.json',
        'bench/*.py', 'bench/*.ts', 'bench/*.mjs'], cwd=ROOT, text=True)
    assert not dirty, 'Commit runtime/evaluator sources before packaging:\n' + dirty
    scope = json.loads((ROOT / '.github/release-scope.json').read_text())
    assert scope['version'] == previous['release_version'] == scope['npmVersion'] and scope['publishNpm']
    assert sha(ROOT / 'target/release/incise') == previous['binary_sha256']
    assert tree(ROOT / 'plugins/pi/extension') == {
        name.removeprefix('extension/'): value
        for name, value in previous['hosts']['pi']['package_sha256'].items()
        if name.startswith('extension/')}
    assert tree(previous['hosts']['pi']['plugin_package']) == previous['hosts']['pi']['package_sha256']
    assert tree(previous['hosts']['hermes']['plugin_package']) == previous['hosts']['hermes']['package_sha256']
    output.mkdir(parents=True)
    archives = output / 'archives'
    archives.mkdir()
    result = {**previous, 'source_commit': subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'built_utc': datetime.now(timezone.utc).isoformat(), 'hosts': {}}
    for prefix in ['cli', 'native']:
        source = Path(previous[prefix + '_archive'])
        assert sha(source) == previous[prefix + '_archive_sha256']
        target = archives / source.name
        shutil.copy2(source, target)
        assert sha(target) == sha(source)
        result[prefix + '_archive'] = str(target)
    extract(result['cli_archive'], output / 'cli')
    result['binary'] = str(output / 'cli/incise')
    assert sha(result['binary']) == previous['binary_sha256']
    pi = previous['hosts']['pi']
    source = Path(pi['plugin_archive'])
    assert sha(source) == pi['plugin_archive_sha256']
    target = archives / source.name
    shutil.copy2(source, target)
    extract(target, output / 'pi')
    assert tree(output / 'pi/package') == pi['package_sha256']
    result['hosts']['pi'] = {**pi, 'plugin_archive': str(target),
                             'plugin_package': str(output / 'pi/package')}
    staging = output / 'staging/incise'
    staging.mkdir(parents=True)
    for name in HERMES_FILES:
        shutil.copy2(ROOT / 'plugins/hermes' / name, staging / name)
    shutil.copy2(ROOT / 'LICENSE', staging / 'LICENSE')
    skill = staging / 'skills/incise-check'
    (skill / 'scripts').mkdir(parents=True)
    shutil.copy2(ROOT / 'skills/incise-check/SKILL.md', skill / 'SKILL.md')
    shutil.copy2(ROOT / 'plugins/hermes/skills/incise-check/scripts/check.py', skill / 'scripts/check.py')
    (staging / 'examples').mkdir()
    shutil.copy2(ROOT / 'plugins/hermes/examples/sensenova-models.json', staging / 'examples/sensenova-models.json')
    archive = archives / f"incise-hermes-v{scope['version']}.tar.gz"
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(staging, arcname='incise')
    extract(archive, output / 'hermes')
    current = tree(output / 'hermes/incise')
    assert current == tree(staging)
    changed = sorted(k for k in set(current) | set(previous['hosts']['hermes']['package_sha256'])
                     if current.get(k) != previous['hosts']['hermes']['package_sha256'].get(k))
    assert changed == ['README.md', 'prepared_report.py', 'safe_routed.py'], changed
    result['hosts']['hermes'] = {'plugin_package': str(output / 'hermes/incise'),
        'package_sha256': current, 'plugin_archive': str(archive), 'plugin_archive_sha256': sha(archive)}
    result['unchanged_artifact_proof'] = {'previous_manifest': str(previous_manifest),
        'previous_manifest_sha256': sha(previous_manifest), 'exact_archive_reuse': ['cli', 'native', 'pi'],
        'hermes_changed_files': changed,
        'scope': 'Exact reused archives and extracted file maps; Hermes-only code change requires new host qualification.'}
    (archives / 'SHA256SUMS').write_text(''.join(sha(p) + '  ' + p.name + '\n'
        for p in sorted(archives.iterdir()) if p.is_file()))
    (output / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous_manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = build(args.previous_manifest, args.output)
    print(json.dumps({'manifest': str(args.output.resolve() / 'manifest.json'),
                      'source_commit': result['source_commit'],
                      'unchanged_artifact_proof': result['unchanged_artifact_proof']}, indent=2))
