"""Freeze evaluator inputs and the SDK under ignored target/ before long native runs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from sensenova_pi_candidate_approval_v3 import sdk_digest

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('plans', nargs='+', type=Path)
    args = parser.parse_args()
    destination = args.destination.resolve()
    assert destination.is_relative_to(ROOT / 'target') and not destination.exists()
    files, plans, dependencies, external = {}, {}, set(), {}
    for path in args.plans:
        path = path.resolve()
        plan = json.loads(path.read_text())
        assert plan['pi_sdk'] == str(destination / 'plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js')
        assert all(Path(value).is_absolute() and Path(value).is_relative_to(ROOT / 'bench/results') for value in plan['results'].values())
        dependencies.add(plan['pi_dependencies_sha256'])
        plans[str(path.relative_to(ROOT))] = sha(path)
        for name, digest in {**plan['source_sha256'], **plan['fixture_sha256']}.items():
            if Path(name).is_absolute():
                assert sha(Path(name)) == digest
                external[name] = digest
                continue
            assert '..' not in Path(name).parts
            assert name not in files or files[name] == digest
            files[name] = digest
    for name, digest in plans.items():
        assert name not in files or files[name] == digest
        files[name] = digest
    # Permit the unchanged strict gate to run from the frozen source too.
    for name in ['sensenova_pi_full56_v2_20261201_plan.json',
                 'sensenova_hermes_full56_v2_20261201_plan.json',
                 'sensenova_receipt_context_v1_20261201_addendum.json',
                 'sensenova_full56_gate_v1_20261201_addendum.json']:
        files['bench/' + name] = sha(ROOT / 'bench' / name)
    assert not subprocess.check_output(['git', 'status', '--porcelain', '--', 'bench/corpus'], cwd=ROOT)
    corpus = subprocess.check_output(['git', 'ls-files', '-z', '--', 'bench/corpus'], cwd=ROOT).decode().split('\0')
    for name in filter(None, corpus):
        files[name] = sha(ROOT / name)
    assert len(dependencies) == 1
    expected_sdk = next(iter(dependencies))
    sdk = ROOT / 'plugins/pi/node_modules'
    assert sdk_digest(sdk) == expected_sdk
    for name, digest in files.items():
        assert sha(ROOT / name) == digest, name
    for path in sdk.rglob('*'):
        if path.is_symlink():
            assert path.resolve().is_relative_to(sdk.resolve()), 'External SDK symlink: ' + str(path)
    destination.mkdir(parents=True)
    for name, digest in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
        assert sha(target) == digest
    copied_sdk = destination / 'plugins/pi/node_modules'
    shutil.copytree(sdk, copied_sdk, symlinks=True)
    assert sdk_digest(copied_sdk) == sdk_digest(sdk) == expected_sdk
    manifest = {'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'snapshot_root': str(destination), 'source_files': files, 'plans': plans,
                'sdk_sha256': expected_sdk, 'external_inputs': external,
                'scope': 'Byte-identical evaluator/fixture/SDK copies, no product or host patches. Outputs remain in the original absolute result pools. Native sandbox policies continue to exclude evaluator/oracle files while allowing read-only SDK access.'}
    (destination / 'snapshot.json').write_text(json.dumps(manifest, indent=2) + '\n')
    # Child policies already deny these writes; make accidental outer edits fail too.
    for path in sorted(destination.rglob('*'), reverse=True):
        if not path.is_symlink():
            path.chmod(0o555 if path.is_dir() or path.stat().st_mode & 0o111 else 0o444)
    destination.chmod(0o555)
    print(json.dumps({'snapshot': str(destination), 'files': len(files), 'sdk_sha256': expected_sdk,
                      'manifest_sha256': sha(destination / 'snapshot.json')}))


if __name__ == '__main__':
    main()
