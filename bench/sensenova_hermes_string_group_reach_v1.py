"""Preregistered string-group hook reach; no inference or accuracy transfer."""
import argparse
import ast
import json
import os
from pathlib import Path
import tempfile

import sensenova_hermes_observation_replay_v1 as replay


def normalized_ast(package, current):
    source = (package / 'safe_routed.py').read_text()
    if current:
        new = '''            if self._sense_nova(model):
                spec = sensenova_string_group_route(str(user_message or ""), cwd)
            if spec is None:
                spec = inkling_whole_table_route(str(user_message or ""), cwd)'''
        old = '''            spec = inkling_whole_table_route(str(user_message or ""), cwd)'''
        assert source.count(new) == 1
        source = source.replace(new, old)
    module = ast.parse(source)
    helpers = [n for n in module.body if isinstance(n, ast.FunctionDef)
               and n.name == 'sensenova_string_group_route']
    assert len(helpers) == int(current)
    module.body = [n for n in module.body if n not in helpers]
    return ast.dump(module, include_attributes=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old_manifest', type=Path)
    parser.add_argument('new_manifest', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--plan', action='append', required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    manifests = [json.loads(p.read_text()) for p in [args.old_manifest, args.new_manifest]]
    packages = [Path(m['hosts']['hermes']['plugin_package']) for m in manifests]
    for package, manifest in zip(packages, manifests):
        assert replay.tree(package) == manifest['hosts']['hermes']['package_sha256']
        assert replay.sha(manifest['hosts']['hermes']['plugin_archive']) == manifest['hosts']['hermes']['plugin_archive_sha256']
    assert normalized_ast(packages[0], False) == normalized_ast(packages[1], True)
    old_map, new_map = [m['hosts']['hermes']['package_sha256'] for m in manifests]
    assert {k for k in set(old_map) | set(new_map) if old_map.get(k) != new_map.get(k)} == {'safe_routed.py'}
    assert manifests[0]['binary_sha256'] == manifests[1]['binary_sha256']
    os.environ['INCISE_BIN'] = manifests[1]['binary']
    plugins = [replay.load(package) for package in packages]
    rows = []
    for value in args.plan:
        population, path = value.split('=', 1)
        plan = json.loads(Path(path).read_text())
        with tempfile.TemporaryDirectory(prefix='incise-string-group-reach-') as directory:
            project = Path(directory) / 'project'
            replay.copy_fixture(replay.ROOT / plan['fixture_root'], project)
            before = replay.tree(project)
            for case in plan['cases']:
                for index, step in enumerate(case['turns'], 1):
                    outputs = [replay.hooks(p, step['prompt'], project, plan['model']) for p in plugins]
                    rows.append(dict(population=population, case=case['id'], turn=index,
                                     equal=outputs[0] == outputs[1]))
            assert replay.tree(project) == before
    for package, manifest in zip(packages, manifests):
        assert replay.tree(package) == manifest['hosts']['hermes']['package_sha256']
    changes = [r for r in rows if not r['equal']]
    result = dict(source_commits=[m['source_commit'] for m in manifests],
                  archives=[m['hosts']['hermes']['plugin_archive_sha256'] for m in manifests],
                  strict_other_ast_equal=True, rows=rows, changes=changes,
                  decision='PASS initial hook parity' if not changes else 'FAIL initial hook parity',
                  scope='Actual CLI readers on unchanged initial frozen fixtures. Not resumed-state/native-wire parity, model accuracy or speed. Global parity failure is retained separately from declared reach.')
    args.output.mkdir(parents=True)
    (args.output / 'global_parity.json').write_text(json.dumps(result, indent=2) + '\n')
    expected = [dict(population='positive56', case='metadata-across-documents', turn=1, equal=False)]
    assert changes == expected, changes
    result = dict(decision='PASS preregistered metadata-first-turn reach',
                  global_parity='FAIL retained in global_parity.json',
                  strict_other_ast_equal=True, changed_initial_hooks=changes,
                  negative_initial_hooks_equal=all(r['equal'] for r in rows if r['population'] == 'negative5'),
                  scope='Both metadata turns require actual live resumed validation. Negative reuse also requires all native wire controls; this result alone does not transfer accuracy.')
    (args.output / 'declared_reach.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
