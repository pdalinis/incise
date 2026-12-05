"""Exercise current fixes from the extracted Hermes archive with actual installed file guards."""
from pathlib import Path
from unittest.mock import patch
import datetime
import hashlib
import json
import os
import shutil
import sys
import tempfile

root = Path.cwd()
work = Path('/private/tmp/incise-mellum-paired-package-preflight-v7')
out = root / 'bench/results/mellum_paired_package_preflight_v13_20261204'
host = Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace')
sys.path.insert(0, str(host))
sys.path.insert(0, str(work / 'hermes-installed'))
sys.path.insert(0, str(root / 'bench'))
project = Path(tempfile.mkdtemp(prefix='incise-installed-mellum-current-', dir='/private/tmp'))
os.environ.update(INCISE_BIN=str(work / 'target/release/incise'), INCISE_PROFILE='safe-routed', HERMES_WRITE_SAFE_ROOT=str(project))
os.environ.pop('INCISE_MODEL_FAMILY', None)
import incise as plugin
from incise import safe_routed
from agent import file_safety
import incise_ops

assert plugin.safety._fs is file_safety
assert Path(file_safety.__file__).resolve().is_relative_to(host)
assert Path(plugin.__file__).resolve().is_relative_to(work / 'hermes-installed')
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
cases = {c['id']: c for c in json.loads((root / 'bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json').read_text())['cases']}
mutations = []
for case_id, name in [('experiment-child', 'section_insert_target'), ('ordered-remove', 'list_remove_target'),
                      ('validation-promote', 'section_set_level_target'), ('metadata-nested', 'frontmatter_set_boolean')]:
    case = cases[case_id]
    path = project / (case_id + '.md')
    shutil.copyfile(root / case['fixture'], path)
    before = path.read_bytes()
    adapter = safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
        standard_tools=['md_outline', 'section_edit', 'md_lists', 'list_edit', 'frontmatter_edit'],
        serialize_write=plugin._serialize_write, tool_error=plugin.tool_error, tool_result=plugin.tool_result)
    meta = dict(session_id=case_id, task_id='task', turn_id='turn')
    with patch.object(safe_routed, '_run_read', wraps=safe_routed._run_read) as reads:
        adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=f'In `{path}`: ' + case['instruction'])
    state = adapter._states[(meta['session_id'], meta['task_id'])]
    assert state.spec is not None and state.spec.schema['name'] == name
    assert state.spec.hash == hashlib.sha256(before).hexdigest() and path.read_bytes() == before
    arguments = state.spec.arguments({})
    result = json.loads(adapter.tool_execution(name, args={},
        next_call=lambda values: adapter.execute(name, values, **meta), **meta))
    expected = before.decode()
    for operation in case['expected_operations']:
        expected, error = incise_ops.apply_op(expected, operation['operation'], operation['arguments'])
        assert error is None
    assert path.read_bytes() == expected.encode() and sha(path) == case['expected_sha256']
    assert result['verification']['verified'] and result['verification']['report']['hash'] == sha(path)
    mutations.append({'case_id': case_id, 'tool': name, 'reader_operations': [c.args[0] for c in reads.call_args_list],
                      'prepared_arguments': arguments, 'whole_document_independent_oracle_match': True,
                      'actual_final_hash': sha(path), 'mutation': result, 'file_guards_stubbed': False})

case = cases['ambiguous-log']
path = project / 'clarification.md'
shutil.copyfile(root / case['fixture'], path)
before = path.read_bytes()
adapter = safe_routed.SafeRoutedAdapter(requested_profile='safe-routed',
    standard_tools=['md_outline', 'section_edit'], serialize_write=plugin._serialize_write,
    tool_error=plugin.tool_error, tool_result=plugin.tool_result)
meta = dict(session_id='clarification', task_id='task', turn_id='turn')
prompt = f'In `{path}`: ' + case['instruction']
with patch.object(safe_routed, '_run_read', wraps=safe_routed._run_read) as reads:
    context = adapter.pre_llm_call(**meta, model='mellum21-instruct-q8', user_message=prompt)
state = adapter._states[(meta['session_id'], meta['task_id'])]
observation = state.mellum_clarification
assert observation and observation['hash'] == sha(path)
assert observation['candidates'] == ['Studio notebook > Experiments > Glaze trials > Log', 'Studio notebook > Index > Log']
assert state.policy.kind == 'clarification' and state.spec is None
assert 'host performed actual incise outline' in context['context'].lower()
request = {'model': 'mellum21-instruct-q8', 'tools': [
    {'type': 'function', 'function': {'name': n, 'parameters': {}}} for n in ['read_file', 'terminal']],
    'messages': [{'role': 'user', 'content': prompt}]}
final = adapter.llm_request(request=request, model='mellum21-instruct-q8', **meta)['request']
assert final['tool_choice'] == 'none' and observation['question'] in final['messages'][-1]['content']
assert adapter.pre_tool_call('section_edit', session_id=meta['session_id'], task_id=meta['task_id'])['action'] == 'block'
assert path.read_bytes() == before
clarification = {'reader_operations': [c.args[0] for c in reads.call_args_list], 'observation': observation,
                 'whole_document_unchanged': True, 'mutation_blocked': True, 'reply_guidance_verified': True,
                 'file_guards_stubbed': False}
freeze = json.loads((root / 'bench/results/mellum_studio_regression_freeze_v9_20261204.json').read_text())
assert all(sha(root / p) == h for p, h in freeze['source_union_sha256'].items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'scope': __doc__,
          'extracted_plugin': str(Path(plugin.__file__).resolve()), 'actual_file_safety_module': str(Path(file_safety.__file__).resolve()),
          'mutations': mutations, 'clarification': clarification, 'source_union_verified': len(freeze['source_union_sha256']),
          'actual_model_calls': 0, 'candidate_gate': False,
          'limits': 'Extracted archive adapter/CLI integration only;no ordinary Hermes CLI/model or restrictive child OS sandbox claim.'}
with (out / 'hermes-additional-canaries.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'mutations': len(mutations), 'clarification': True, 'file_guards_stubbed': False, 'actual_model_calls': 0}))
