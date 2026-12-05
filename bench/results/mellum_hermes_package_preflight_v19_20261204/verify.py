"""Build the actual Hermes archive and exercise current repairs after extraction."""
from pathlib import Path
import datetime
import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import yaml

root = Path.cwd()
out = Path(__file__).resolve().parent
work = Path('/private/tmp/incise-mellum-hermes-package-v19')
assert not work.exists()
work.mkdir()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
source = {}
for folder in ['plugins/hermes', 'skills/incise-check']:
    for item in (root / folder).rglob('*'):
        if not item.is_file() or '__pycache__' in item.parts or item.suffix == '.pyc':
            continue
        rel = item.relative_to(root)
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item, target)
        source[str(rel)] = sha(item)
shutil.copyfile(root / 'LICENSE', work / 'LICENSE')
manifest = work / 'plugins/hermes/plugin.yaml'
before = manifest.read_text()
assert 'version: 0.10.0-preview.1\n' in before
manifest.write_text(before.replace('version: 0.10.0-preview.1\n', 'version: 0.10.0-preview.2\n'))
prior = read(root / 'bench/results/mellum_paired_package_preflight_v13_20261204/preparation.json')
rust = {p: h for p, h in prior['source_sha256'].items()
        if p.startswith('crates/') or p in ['Cargo.toml', 'Cargo.lock']}
assert len(rust) == 37 and all(sha(root / p) == h for p, h in rust.items())
binary = Path('/private/tmp/incise-mellum-paired-package-preflight-v7/target/release/incise')
assert sha(binary) == prior['reused_unchanged_rust_build']['binary_sha256']
assert subprocess.check_output([binary, '--version'], text=True).strip() == 'incise 0.10.0-preview.2'
for args in [[], ['--profile', 'safe-small']]:
    assert subprocess.check_output([binary, 'schema', *args]) == subprocess.check_output([root / 'target/debug/incise', 'schema', *args])
workflow = root / '.github/workflows/release.yml'
steps = {step.get('name'): step for step in yaml.safe_load(workflow.read_text())['jobs']['package-hermes']['steps']}
recipe = []
for name in ['Create Hermes plugin archive', 'Verify Hermes plugin archive']:
    result = subprocess.run(['bash', '-e', '-c', steps[name]['run']], cwd=work,
        env={**os.environ, 'COPYFILE_DISABLE': '1', 'GITHUB_REF_NAME': 'v0.10.0-preview.2'},
        capture_output=True, text=True, check=True)
    recipe.append({'step': name, 'exit': result.returncode})
archive = work / 'dist/incise-hermes-v0.10.0-preview.2.tar.gz'
installed = work / 'installed'
installed.mkdir()
with tarfile.open(archive) as tar:
    assert all(not member.issym() and not member.islnk() and
        (member.name == 'incise' or member.name.startswith('incise/')) for member in tar.getmembers())
    tar.extractall(installed, filter='data')
modules = sorted((installed / 'incise').glob('*.py'))
assert len(modules) == 22
for module in modules:
    assert module.read_bytes() == (root / 'plugins/hermes' / module.name).read_bytes()
host = Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace')
project = Path(tempfile.mkdtemp(prefix='incise-mellum-packaged-scoped-cell-', dir='/private/tmp'))
os.environ.update(INCISE_BIN=str(binary), INCISE_PROFILE='safe-routed', HERMES_WRITE_SAFE_ROOT=str(project))
os.environ.pop('INCISE_MODEL_FAMILY', None)
sys.path[:0] = [str(installed), str(host)]
import incise as plugin
from agent import file_safety
assert plugin.safety._fs is file_safety
assert Path(plugin.__file__).resolve().is_relative_to(installed)
for module in modules:
    importlib.import_module('incise' + ('.' + module.stem if module.stem != '__init__' else ''))
path = project / 'identity.md'
fixture = root / 'bench/synthetic/mellum-kb-independent4-v1-20261204/identity.md'
shutil.copyfile(fixture, path)
before = path.read_bytes()
adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
    standard_tools=['md_tables', 'table_get', 'table_edit'], serialize_write=plugin._serialize_write,
    tool_error=plugin.tool_error, tool_result=plugin.tool_result)
meta = dict(session_id='packaged-scoped-cell', task_id='task', turn_id='turn')
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: '
    'In Materials, change Owner to Noor for the row with Material Linen. Preserve Quantity and the Loan stock table.')
state = adapter._states[(meta['session_id'], meta['task_id'])]
assert state.spec and state.spec.schema['name'] == 'table_update_cell_target'
assert state.spec.hash == sha(path) and path.read_bytes() == before
result = json.loads(adapter.tool_execution('table_update_cell_target', args={},
    next_call=lambda values: adapter.execute('table_update_cell_target', values, **meta), **meta))
assert path.read_bytes() == before.replace(b'| Linen | 3 rolls | Shelf A | Rae |', b'| Linen | 3 rolls | Shelf A | Noor |')
assert result['verification']['verified'] and result['verification']['report']['hash'] == sha(path)
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message='Correct a spelling error inside the existing paragraph.')
state = adapter._states[(meta['session_id'], meta['task_id'])]
assert state.spec is None and state.family is None
before_guard = path.read_bytes()
refused = adapter.pre_tool_call('patch', args={'path': str(path),
    'old_string': '|| Linen | 3 rolls | Shelf A | Noor |',
    'new_string': '|| Linen | 3 rolls | Shelf A | Rae |'}, **meta)
assert refused['action'] == 'block' and 'fuzzy' in refused['message'] and path.read_bytes() == before_guard
assert adapter.pre_tool_call('patch', args={'mode': 'patch', 'patch': 'opaque'}, **meta)['action'] == 'block'
task_file = project / 'studio.md'
shutil.copyfile(root / 'bench/synthetic/mellum-kb-independent4-v1-20261204/studio.md', task_file)
task_before = task_file.read_bytes()
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{task_file}`: '
    'Append an unchecked "Sweep floor" task to Weekend tasks.')
task_state = adapter._states[(meta['session_id'], meta['task_id'])]
assert task_state.spec and task_state.spec.schema['name'] == 'list_append_target'
assert task_state.spec.hash == sha(task_file) and task_file.read_bytes() == task_before
task_detour = adapter.pre_tool_call('section_edit', args={'path': str(task_file),
    'action': 'append', 'section': {'heading': 'Weekend tasks'}, 'text': '- [ ] Sweep floor'}, **meta)
assert task_detour['action'] == 'block' and 'list_edit' in task_detour['message']
task_result = json.loads(adapter.tool_execution('list_append_target', args={},
    next_call=lambda values: adapter.execute('list_append_target', values, **meta), **meta))
assert task_file.read_bytes() == task_before.replace(b'- [ ] Open windows\n', b'- [ ] Open windows\n- [ ] Sweep floor\n')
assert task_result['verification']['verified'] and task_result['verification']['report']['hash'] == sha(task_file)
task_lists = json.loads(subprocess.check_output([binary, 'lists', str(task_file), '--json'], text=True))
assert '5 items, tight, 5 task checkboxes' in task_lists['text']
nested_before = task_file.read_bytes()
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{task_file}`: '
    'Delete the nested Wash brushes task from Weekend tasks, retaining Prepare studio and Label pigments.')
nested_state = adapter._states[(meta['session_id'], meta['task_id'])]
assert nested_state.spec and nested_state.spec.schema['name'] == 'list_remove_target'
assert nested_state.spec.hash == sha(task_file) and task_file.read_bytes() == nested_before
nested_result = json.loads(adapter.tool_execution('list_remove_target', args={},
    next_call=lambda values: adapter.execute('list_remove_target', values, **meta), **meta))
assert task_file.read_bytes() == nested_before.replace(b'  - [ ] Wash brushes\n', b'')
assert nested_result['verification']['verified'] and nested_result['verification']['report']['hash'] == sha(task_file)
row_before = task_file.read_bytes()
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{task_file}`: '
    'Append a Materials row with Material Cotton tape, Quantity 4 spools, Location Shelf B, and Owner Noor.')
row_state = adapter._states[(meta['session_id'], meta['task_id'])]
assert row_state.spec and row_state.spec.schema['name'] == 'table_add_row_target'
assert row_state.spec.hash == sha(task_file) and task_file.read_bytes() == row_before
row_detour = adapter.pre_tool_call('section_edit', args={'path': str(task_file), 'action': 'append',
    'section': {'heading': 'Materials'}, 'text': '| Cotton tape | 4 spools | Shelf B | Noor |'}, **meta)
assert row_detour['action'] == 'block' and 'table_edit' in row_detour['message']
row_result = json.loads(adapter.tool_execution('table_add_row_target', args={},
    next_call=lambda values: adapter.execute('table_add_row_target', values, **meta), **meta))
assert task_file.read_bytes() == row_before.replace(b'| Old wax | 1 block | Cupboard | Rae |\n',
    b'| Old wax | 1 block | Cupboard | Rae |\n| Cotton tape | 4 spools | Shelf B | Noor |\n')
assert row_result['verification']['verified'] and row_result['verification']['report']['hash'] == sha(task_file)
row_membership = json.loads(subprocess.check_output([binary, 'rows', str(task_file), '--args',
    json.dumps({'table': {'heading': 'Materials'}}), '--json'], text=True))
assert row_membership['rows']['total'] == 4
assert row_membership['rows']['rows'][-1] == ['Cotton tape', '4 spools', 'Shelf B', 'Noor']
entry_file = project / 'entry-journal.md'
shutil.copyfile(root / 'bench/synthetic/mellum-kb-independent5-v1-20261204/journal.md', entry_file)
entry_before = entry_file.read_bytes()
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{entry_file}`: '
    'Change the Custodian of the "East | West" equipment entry to Inez without altering its label or other cells.')
entry_state = adapter._states[(meta['session_id'],meta['task_id'])]
assert entry_state.spec and entry_state.spec.schema['name'] == 'table_update_cell_target'
assert entry_state.spec.hash == sha(entry_file) and entry_file.read_bytes() == entry_before
entry_result = json.loads(adapter.tool_execution('table_update_cell_target',args={},
    next_call=lambda values: adapter.execute('table_update_cell_target',values,**meta),**meta))
assert entry_file.read_bytes() == entry_before.replace(b'| East \x5c| West | Teo | 4 | cupboard |',b'| East \x5c| West | Inez | 4 | cupboard |')
assert entry_file.read_bytes() != entry_before
assert entry_result['verification']['verified'] and entry_result['verification']['report']['hash'] == sha(entry_file)
entry_rows = json.loads(subprocess.check_output([binary,'rows',str(entry_file),'--args',json.dumps({'table':{'heading':'Wetland field journal > Equipment loans'}}),'--json'],text=True))
assert entry_rows['rows']['total'] == 3 and entry_rows['rows']['rows'][1] == ['East \\| West','Inez','4','cupboard']
nested_file = project / 'nested-state.md'
shutil.copyfile(root / 'bench/synthetic/mellum-kb-independent6-v1-20261204/library.md',nested_file)
nested_before = nested_file.read_bytes()
adapter.pre_llm_call(**meta,model='mellum21-instruct-q8',user_message=f'In `{nested_file}`: '
    'In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.')
nested_state = adapter._states[(meta['session_id'],meta['task_id'])]
assert nested_state.spec and nested_state.spec.schema['name'] == 'list_set_checked_target'
assert nested_state.spec.hash == sha(nested_file) and nested_file.read_bytes() == nested_before
nested_state_result = json.loads(adapter.tool_execution('list_set_checked_target',args={},
    next_call=lambda values: adapter.execute('list_set_checked_target',values,**meta),**meta))
assert nested_file.read_bytes() == nested_before.replace(b'  * [ ] Switch off lamp\n',b'  * [x] Switch off lamp\n')
assert nested_state_result['verification']['verified'] and nested_state_result['verification']['report']['hash'] == sha(nested_file)
nested_items = json.loads(subprocess.check_output([binary,'items',str(nested_file),'--args',
    json.dumps({'list':{'heading':'Home library > Evening routine','ordinal':0}}),'--json'],text=True))
assert nested_items['list']['items'][2] == {'text':'Switch off lamp','depth':1,'parent':0,'checked':True}
bridge_path = root / 'bench/results/mellum_nested_checkbox_state_v1_20261204/retained-pi-verification.json'
assert read(bridge_path)['candidate_gate'] and not read(bridge_path)['release_candidate_gate']
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Unpublished current-source Hermes archive proof with real installed guards and matching private preview.2 CLI;zero model calls,not full paired package,live qualification,platformCI or RC.',
    'private_root': str(work), 'prospective_version': '0.10.0-preview.2',
    'source_sha256': source, 'release_workflow_sha256': sha(workflow),
    'actual_recipe_steps': recipe, 'archive_sha256': sha(archive),
    'extracted_modules_byte_equal': len(modules), 'actual_installed_guards': str(Path(file_safety.__file__).resolve()),
    'file_guards_stubbed': False, 'unchanged_rust_source_inputs': 37,
    'private_binary_sha256': sha(binary), 'schemas_equal_to_B1': True,
    'packaged_scoped_cell': result, 'packaged_fuzzy_patch_refusal': refused,
    'packaged_opaque_patch_refusal': True,
    'packaged_named_row_addition': row_result, 'packaged_named_row_section_refusal': row_detour, 'packaged_named_row_membership': row_membership, 'packaged_nested_task_removal': nested_result, 'packaged_task_append': task_result, 'packaged_task_lists': task_lists,
    'packaged_task_section_refusal': task_detour,
    'packaged_parent_state':nested_state_result,'packaged_parent_items':nested_items,'retained_pi_old_workflows': 128, 'retained_pi_bridge_sha256': sha(bridge_path), 'packaged_entry_cell': entry_result, 'packaged_entry_rows': entry_rows,
    'pi_packaging': 'Separate current pairedv15 proof required;earlier packages are historical after parent-state binding.',
    'actual_model_calls': 0, 'candidate_gate': False, 'producer_sha256': sha(__file__),
}
shutil.copyfile(archive, out / archive.name)
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'extracted_modules': len(modules), 'scoped_cell_pass': True,
    'fuzzy_patch_blocked': True, 'tight_task_append_pass': True, 'nested_task_removal_pass': True, 'named_row_addition_pass': True, 'actual_model_calls': 0, 'candidate_gate': False}))
