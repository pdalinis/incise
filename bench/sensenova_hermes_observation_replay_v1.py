"""Compare exact old/current observation hooks on disposable frozen projects.

This is deterministic component reach evidence, never model accuracy or native
wire qualification. Disable bytecode before importing either immutable package.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import uuid
from unittest.mock import patch

sys.dont_write_bytecode = True

from sensenova_fixture_copy_v1 import copy_fixture
from sensenova_test_plugin_v1 import TemporaryFileSafety

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree(path):
    return {str(p.relative_to(path)): sha(p) for p in path.rglob('*') if p.is_file()}


def load(path):
    name = 'incise_replay_' + uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, path / '__init__.py',
                                                  submodule_search_locations=[str(path)])
    plugin = importlib.util.module_from_spec(spec)
    sys.modules[name] = plugin
    spec.loader.exec_module(plugin)
    plugin.safety._fs = TemporaryFileSafety()
    plugin.safety._IMPORT_ERROR = None
    return plugin


def unaffected_ast(path):
    module = ast.parse((path / 'safe_routed.py').read_text())
    excluded = {'readonly_list_observation', 'named_list_membership', 'absent_list_observation'}
    module.body = [node for node in module.body
                   if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name not in excluded]
    for node in module.body:
        if isinstance(node, ast.ClassDef) and node.name == 'SafeRoutedAdapter':
            node.body = [method for method in node.body
                         if not isinstance(method, ast.FunctionDef) or method.name != '_resolve_policy']
    return ast.dump(module, include_attributes=False)


def hooks(plugin, prompt, project, model):
    names = [s['name'] for s in plugin.schema_cache.edit_tools() + plugin.schema_cache.structural_tools()]
    adapter = plugin.safe_routed.SafeRoutedAdapter(
        requested_profile='auto', standard_tools=names,
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    context = dict(session_id='replay', task_id='replay', turn_id='replay', model=model, cwd=str(project))
    read = plugin.safe_routed.readonly_list_observation
    with patch.object(adapter, '_cwd', return_value=str(project)), \
            patch.object(plugin.safe_routed, 'readonly_list_observation', wraps=read) as calls:
        prepared = adapter.pre_llm_call(user_message=prompt, **context)
    def tool(name):
        return {'type': 'function', 'function': {'name': name, 'description': name,
                'parameters': {'type': 'object', 'properties': {}}}}
    request = {'messages': [{'role': 'system', 'content': 'Replay system'}],
               'tools': [tool(n) for n in ['read_file', 'terminal', 'write_file'] + names]}
    rendered = adapter.llm_request(request=request, **context)
    return json.dumps([prepared, rendered], sort_keys=True, ensure_ascii=False), calls.call_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old_manifest', type=Path)
    parser.add_argument('new_manifest', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--plan', action='append', required=True, help='LABEL=PLAN')
    args = parser.parse_args()
    assert not args.output.exists(), 'Never overwrite evidence'
    manifests = [json.loads(p.read_text()) for p in [args.old_manifest, args.new_manifest]]
    packages = [Path(m['hosts']['hermes']['plugin_package']) for m in manifests]
    for package, manifest in zip(packages, manifests):
        assert tree(package) == manifest['hosts']['hermes']['package_sha256']
        assert sha(manifest['hosts']['hermes']['plugin_archive']) == manifest['hosts']['hermes']['plugin_archive_sha256']
    assert unaffected_ast(packages[0]) == unaffected_ast(packages[1])
    maps = [m['hosts']['hermes']['package_sha256'] for m in manifests]
    assert {key for key in set(maps[0]) | set(maps[1]) if maps[0].get(key) != maps[1].get(key)} == {'safe_routed.py'}
    assert manifests[0]['binary_sha256'] == manifests[1]['binary_sha256']
    os.environ['INCISE_BIN'] = manifests[1]['binary']
    plugins = [load(package) for package in packages]
    result = {'source_commits': [m['source_commit'] for m in manifests],
              'archives': [m['hosts']['hermes']['plugin_archive_sha256'] for m in manifests],
              'populations': {}, 'unaffected_ast_equal': True}
    for value in args.plan:
        label, path = value.split('=', 1)
        plan = json.loads(Path(path).read_text())
        rows = []
        with tempfile.TemporaryDirectory(prefix='incise-observation-replay-') as directory:
            project = Path(directory) / 'project'
            copy_fixture(ROOT / plan['fixture_root'], project)
            before = tree(project)
            for case in plan['cases']:
                for index, step in enumerate(case['turns'], 1):
                    outputs = [hooks(plugin, step['prompt'], project, plan['model']) for plugin in plugins]
                    rows.append({'case': case['id'], 'turn': index,
                                 'equal': outputs[0][0] == outputs[1][0],
                                 'old_resolver_calls': outputs[0][1], 'new_resolver_calls': outputs[1][1]})
            assert tree(project) == before
        result['populations'][label] = {'turns': len(rows), 'all_equal': all(row['equal'] for row in rows), 'rows': rows}
    # Importing either package must not have added bytecode or changed any byte.
    for package, manifest in zip(packages, manifests):
        assert tree(package) == manifest['hosts']['hermes']['package_sha256']
    result['scope'] = ('Initial frozen fixture per population; actual version-matched CLI reads, no edits/inference. '
                       'Identical representative hook inputs compare serialized pre_llm_call/llm_request output; '
                       'not a native wire/resumed-file-state replay, causal speed result or new-source model qualification.')
    result['decision'] = 'PASS deterministic initial-state hook parity' if all(
        p['all_equal'] for p in result['populations'].values()) else 'FAIL deterministic initial-state hook parity'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'populations'}))


if __name__ == '__main__':
    main()
