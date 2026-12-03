"""Build a contextual-table strict Pi candidate, reusing exact CLI/native/Hermes archives."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess

from sensenova_candidate_packages_v2 import ROOT, HERMES_FILES, extract, sha, tree


def build(previous_manifest, output):
    previous_manifest = Path(previous_manifest).resolve()
    previous = json.loads(previous_manifest.read_text())
    output = Path(output).resolve()
    assert not output.exists(), 'Never replace candidate artifacts'
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=all', '--',
        'Cargo.toml', 'Cargo.lock', 'crates', 'plugins', '.github/release-scope.json',
        'bench/*.py', 'bench/*.ts', 'bench/*.mjs'], cwd=ROOT, text=True)
    assert not dirty, 'Commit runtime/evaluator sources before packaging:\n' + dirty
    scope = json.loads((ROOT / '.github/release-scope.json').read_text())
    assert scope['version'] == previous['release_version'] == scope['npmVersion'] and scope['publishNpm']
    assert sha(ROOT / 'target/release/incise') == previous['binary_sha256']
    for name in HERMES_FILES:
        assert sha(ROOT / 'plugins/hermes' / name) == previous['hosts']['hermes']['package_sha256'][name], name
    for host in ['pi', 'hermes']:
        assert tree(previous['hosts'][host]['plugin_package']) == previous['hosts'][host]['package_sha256']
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
    hermes = previous['hosts']['hermes']
    source = Path(hermes['plugin_archive'])
    assert sha(source) == hermes['plugin_archive_sha256']
    target = archives / source.name
    shutil.copy2(source, target)
    extract(target, output / 'hermes')
    assert tree(output / 'hermes/incise') == hermes['package_sha256']
    result['hosts']['hermes'] = {**hermes, 'plugin_archive': str(target),
                                'plugin_package': str(output / 'hermes/incise')}
    packed = json.loads(subprocess.check_output(['npm', 'pack', '--offline', '--ignore-scripts',
        '--json', '--pack-destination', str(archives)], cwd=ROOT / 'plugins/pi',
        env={**os.environ, 'npm_config_cache': str(output / 'npm-cache')}, text=True))
    assert len(packed) == 1 and Path(packed[0]['filename']).name == packed[0]['filename']
    archive = archives / packed[0]['filename']
    extract(archive, output / 'pi')
    current = tree(output / 'pi/package')
    old = previous['hosts']['pi']['package_sha256']
    changed = sorted(k for k in set(current) | set(old) if current.get(k) != old.get(k))
    assert changed == ['extension/contextual-table.ts', 'extension/index.ts', 'extension/request-policy.ts', 'extension/safe-routed.ts', 'extension/sensenova-workflow.ts'], changed
    result['hosts']['pi'] = {'plugin_package': str(output / 'pi/package'),
        'package_sha256': current, 'plugin_archive': str(archive), 'plugin_archive_sha256': sha(archive)}
    result['unchanged_artifact_proof'] = {'previous_manifest': str(previous_manifest),
        'previous_manifest_sha256': sha(previous_manifest), 'exact_archive_reuse': ['cli', 'native', 'hermes'],
        'pi_changed_files': changed, 'scope': 'Pi-only strict-opt-in contextual table resolution from genuine active-branch user/read records plus fresh current tables/rows at one guarded hash. Existing compound executor and complete-write selector; default requests and all other package members exact. Original full cross-host qualification remains required; previous native/actual pools are not relabeled.'}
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
