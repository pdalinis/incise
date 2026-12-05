"""Reproduce Hermes55 using the installed native backend on disposable copies."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

root = Path.cwd()
out = Path(__file__).resolve().parent
host = Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace')
project = Path(tempfile.mkdtemp(prefix='incise-mellum-native-patch-v1-', dir='/private/tmp'))
os.environ.update(HERMES_WRITE_SAFE_ROOT=str(project), INCISE_PROFILE='safe-routed',
                  INCISE_BIN=str(root / 'target/debug/incise'))
os.environ.pop('INCISE_MODEL_FAMILY', None)
sys.path.insert(0, str(host))
spec = importlib.util.spec_from_file_location('incise', root / 'plugins/hermes/__init__.py',
    submodule_search_locations=[str(root / 'plugins/hermes')])
plugin = importlib.util.module_from_spec(spec)
sys.modules['incise'] = plugin
spec.loader.exec_module(plugin)
from agent import file_safety
from tools.file_operations import ShellFileOperations
from tools.fuzzy_match import fuzzy_find_and_replace
from incise import markdown_guard
assert plugin.safety._fs is file_safety

class LocalTerminal:
    cwd = str(project)

    def execute(self, command, cwd=None, timeout=None, stdin_data=None):
        result = subprocess.run(command, shell=True, cwd=cwd or self.cwd,
            input=stdin_data, capture_output=True, text=True, timeout=timeout or 30)
        return {'output': result.stdout + result.stderr, 'returncode': result.returncode}

ops = ShellFileOperations(LocalTerminal())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
fixture = root / 'bench/synthetic/mellum-kb-independent4-v1-20261204/identity.md'
path = project / 'identity.md'
shutil.copyfile(fixture, path)
before = path.read_bytes()
args = {'path': str(path), 'old_string': '|| Linen | 3 rolls | Shelf A | Rae |',
        'new_string': '|| Linen | 3 rolls | Shelf A | Noor |'}
assert markdown_guard.generic_change('patch', args, before.decode()) is None
predicted, count, strategy, error = fuzzy_find_and_replace(before.decode(), args['old_string'], args['new_string'])
assert not error and count == 1 and strategy != 'exact'
native = ops.patch_replace(str(path), args['old_string'], args['new_string']).to_dict()
assert not native.get('error') and path.read_bytes() == predicted.encode()
checker = subprocess.run([os.environ['INCISE_BIN'], 'check', str(path), '--json'],
    capture_output=True, text=True)
broken_check = json.loads(checker.stdout)
assert broken_check['status'] == 'error'

guarded_path = project / 'guarded.md'
shutil.copyfile(fixture, guarded_path)
args['path'] = str(guarded_path)
adapter = plugin.safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
    standard_tools=['md_tables', 'table_edit'], serialize_write=plugin._serialize_write,
    tool_error=plugin.tool_error, tool_result=plugin.tool_result)
meta = dict(session_id='native-reproduction', task_id='task', turn_id='turn')
adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=
    'In identity.md: In Materials, change Owner to Noor for the row with Material Linen. '
    'Preserve Quantity and the Loan stock table.')
state = adapter._states[(meta['session_id'], meta['task_id'])]
assert state.spec is None and state.family is None and state.policy is None
decision = adapter.pre_tool_call('patch', args=args, **meta)
assert decision['action'] == 'block'
calls = []
blocked = adapter.tool_execution('patch', args=args,
    next_call=lambda values: calls.append(values), **meta)
assert not calls and json.loads(blocked).get('error') and guarded_path.read_bytes() == before
clean_check = subprocess.run([os.environ['INCISE_BIN'], 'check', str(guarded_path), '--json'],
    capture_output=True, text=True)
assert clean_check.returncode == 0

# Initial single-paragraph bootstrap; prove an allowed exact native prose edit.
prose = project / 'prose.md'
prose.write_text('An old sentence.\n')
prose_args = {'path': str(prose), 'old_string': 'old', 'new_string': 'new'}
assert adapter.pre_tool_call('patch', args=prose_args, **meta) is None
prose_result = ops.patch_replace(str(prose), 'old', 'new').to_dict()
assert not prose_result.get('error') and prose.read_text() == 'An new sentence.\n'
prose_check = subprocess.run([os.environ['INCISE_BIN'], 'check', str(prose), '--json'],
    capture_output=True, text=True)
assert prose_check.returncode == 0
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic installed Hermes native-backend reproduction; zero model calls, not live recovery or RC.',
    'temporary_project': str(project), 'fixture_sha256': sha(fixture),
    'native_fuzzy_strategy': strategy, 'native_result': native,
    'native_corrupted_sha256': sha(path), 'native_checker_exit': checker.returncode,
    'native_checker': broken_check, 'guarded_hook': decision,
    'guarded_execution': json.loads(blocked), 'guarded_file_unchanged': True,
    'guarded_checker': json.loads(clean_check.stdout),
    'exact_prose_native_result': prose_result, 'exact_prose_checker': json.loads(prose_check.stdout),
    'file_guards_stubbed': False, 'actual_model_calls': 0, 'candidate_gate': False,
    'source_sha256': {str(p.relative_to(root)): sha(p) for p in [
        root / 'plugins/hermes/markdown_guard.py', root / 'plugins/hermes/safe_routed.py',
        root / 'plugins/hermes/test_plugin.py']},
    'host_sha256': {str(host / p): sha(host / p) for p in [
        'tools/file_operations.py', 'tools/fuzzy_match.py', 'tools/file_operations_common.py']},
    'binary_sha256': sha(os.environ['INCISE_BIN']), 'producer_sha256': sha(__file__),
}
destination = out / 'native-reproduction.json'
assert not destination.exists()
destination.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'reproduction_verified': True, 'strategy': strategy,
                  'guarded_bytes_unchanged': True, 'exact_native_prose_pass': True}))
