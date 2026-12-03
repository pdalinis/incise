"""Build candidate65 through the unchanged exact-archive V8 packager."""
import argparse
import json
from pathlib import Path
import subprocess

from sensenova_candidate_packages_v2 import ROOT, sha, tree
from sensenova_hermes_candidate_packages_v8 import build as build_exact

PREVIOUS = 'c74b100014b0af6f5355e177971e7f414d52d42044242dccfe07dde0e6391f67'


def build(previous_manifest, output):
    previous_manifest = Path(previous_manifest).resolve()
    assert sha(previous_manifest) == PREVIOUS, 'Require the unchanged candidate64 manifest'
    previous = json.loads(previous_manifest.read_text())
    assert previous['source_commit'] == 'ddd6354b1ad57e9bda01e03ba81017d1ab64c141'
    engineering = json.loads((ROOT / 'bench/results/sensenova_table_reports65_engineering_v1_20261203/result.json').read_text())
    assert engineering['decision'].startswith('PASS deterministic candidate65')
    for path, digest in engineering['source_sha256'].items():
        assert sha(ROOT / path) == digest, ('Unreviewed candidate65 change', path)
    unchanged = ['Cargo.toml', 'Cargo.lock', 'crates', 'plugins/pi', 'LICENSE',
                 'skills', '.github/release-scope.json', '.github/workflows/release.yml']
    assert not subprocess.check_output(['git', 'diff', '--name-only', previous['source_commit'],
                                       'HEAD', '--', *unchanged], cwd=ROOT, text=True)
    # Actual Pi recipes retain the native54 path; verify it in addition to the
    # manifest64 package checked by V8. Neither extraction may be incomplete.
    for seed in [307, 331, 353]:
        plan = json.loads((ROOT / f'bench/sensenova_pi_candidate010_documented_full56_s{seed}_v54_v1_20261203_plan.json').read_text())
        assert plan['package_sha256'] == previous['hosts']['pi']['package_sha256']
        assert tree(plan['plugin_package']) == plan['package_sha256']
    return build_exact(previous_manifest, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous_manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = build(args.previous_manifest, args.output)
    print(json.dumps({'manifest': str(args.output.resolve() / 'manifest.json'),
                      'source_commit': result['source_commit'],
                      'unchanged_artifact_proof': result['unchanged_artifact_proof']}, indent=2))
