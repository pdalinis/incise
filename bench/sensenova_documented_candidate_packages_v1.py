"""Package documentation-only candidate changes while proving runtime byte parity."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

from sensenova_candidate_packages_v2 import ROOT, HERMES_FILES, extract, sha, tree


def changed(old, new):
    return sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))


def build(previous_manifest, output):
    previous_manifest = Path(previous_manifest).resolve()
    previous = json.loads(previous_manifest.read_text())
    output = Path(output).resolve()
    assert not output.exists(), 'Never replace candidate artifacts'
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=all', '--',
        'Cargo.toml', 'Cargo.lock', 'crates', 'plugins', 'README.md', '.github/release-scope.json',
        'bench/*.py', 'bench/*.ts', 'bench/*.mjs'], cwd=ROOT, text=True)
    assert not dirty, 'Commit product/evaluator sources and documentation before packaging:\n' + dirty
    scope = json.loads((ROOT / '.github/release-scope.json').read_text())
    assert scope['version'] == previous['release_version'] == scope['npmVersion']
    assert scope['publishNpm']
    assert sha(ROOT / 'target/release/incise') == previous['binary_sha256']
    for host in ['pi', 'hermes']:
        assert tree(previous['hosts'][host]['plugin_package']) == previous['hosts'][host]['package_sha256']
    for name in HERMES_FILES:
        if name != 'README.md':
            assert sha(ROOT / 'plugins/hermes' / name) == previous['hosts']['hermes']['package_sha256'][name], name
    for prefix in ['cli', 'native']:
        assert sha(previous[prefix + '_archive']) == previous[prefix + '_archive_sha256']
    output.mkdir(parents=True)
    archives = output / 'archives'
    archives.mkdir()
    result = {**previous, 'source_commit': subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'built_utc': datetime.now(timezone.utc).isoformat(), 'hosts': {}}
    native = archives / Path(previous['native_archive']).name
    shutil.copy2(previous['native_archive'], native)
    assert sha(native) == previous['native_archive_sha256']
    result['native_archive'] = str(native)

    extract(previous['cli_archive'], output / 'cli')
    old_cli = tree(output / 'cli')
    shutil.copy2(ROOT / 'README.md', output / 'cli/README.md')
    assert changed(old_cli, tree(output / 'cli')) == ['README.md']
    cli_archive = archives / Path(previous['cli_archive']).name
    with tarfile.open(cli_archive, 'w:gz') as tar:
        for path in sorted((output / 'cli').iterdir()):
            tar.add(path, arcname=path.name)
    result.update(binary=str(output / 'cli/incise'), cli_archive=str(cli_archive),
                  cli_archive_sha256=sha(cli_archive))
    assert sha(result['binary']) == previous['binary_sha256']

    old_hermes = previous['hosts']['hermes']
    assert sha(old_hermes['plugin_archive']) == old_hermes['plugin_archive_sha256']
    extract(old_hermes['plugin_archive'], output / 'hermes')
    hermes_package = output / 'hermes/incise'
    assert tree(hermes_package) == old_hermes['package_sha256']
    shutil.copy2(ROOT / 'plugins/hermes/README.md', hermes_package / 'README.md')
    assert changed(old_hermes['package_sha256'], tree(hermes_package)) == ['README.md']
    hermes_archive = archives / Path(old_hermes['plugin_archive']).name
    with tarfile.open(hermes_archive, 'w:gz') as tar:
        tar.add(hermes_package, arcname='incise')
    result['hosts']['hermes'] = {'plugin_package': str(hermes_package),
        'package_sha256': tree(hermes_package), 'plugin_archive': str(hermes_archive),
        'plugin_archive_sha256': sha(hermes_archive)}

    packed = json.loads(subprocess.check_output(['npm', 'pack', '--offline', '--ignore-scripts',
        '--json', '--pack-destination', str(archives)], cwd=ROOT / 'plugins/pi',
        env={**os.environ, 'npm_config_cache': str(output / 'npm-cache')}, text=True))
    assert len(packed) == 1 and Path(packed[0]['filename']).name == packed[0]['filename']
    pi_archive = archives / packed[0]['filename']
    extract(pi_archive, output / 'pi')
    pi_package = output / 'pi/package'
    assert changed(previous['hosts']['pi']['package_sha256'], tree(pi_package)) == ['README.md']
    result['hosts']['pi'] = {'plugin_package': str(pi_package), 'package_sha256': tree(pi_package),
        'plugin_archive': str(pi_archive), 'plugin_archive_sha256': sha(pi_archive)}
    result['unchanged_artifact_proof'] = {'previous_manifest': str(previous_manifest),
        'previous_manifest_sha256': sha(previous_manifest), 'exact_archive_reuse': ['native'],
        'changed_members': {'cli': ['README.md'], 'pi': ['README.md'], 'hermes': ['README.md']},
        'scope': 'Only packaged README files change. CLI executable, all plugin runtime/schema/config/skill bytes and native archive are exact. This is component parity, not new archive installation/native/model qualification. Existing evidence retains its original package/source scope; original336/full56 gates remain required.'}
    for label, archive, expected in [('cli', cli_archive, tree(output / 'cli')),
                                   ('pi', pi_archive, tree(pi_package)),
                                   ('hermes', hermes_archive, tree(hermes_package))]:
        destination = output / ('verify-' + label)
        extract(archive, destination)
        contents = destination if label == 'cli' else destination / ('package' if label == 'pi' else 'incise')
        assert tree(contents) == expected, label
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
        'source_commit': result['source_commit'], 'unchanged_artifact_proof': result['unchanged_artifact_proof']}, indent=2))
