"""Verify explicit task grammar reach, refusal reach and unchanged Pi sources."""
from pathlib import Path
import datetime
import hashlib
import importlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import types

root = Path.cwd()
out = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
package = types.ModuleType('incise')
package.__path__ = [str(root / 'plugins/hermes')]
sys.modules['incise'] = package
after = importlib.import_module('incise.mellum_literal_plan')
workflow = importlib.import_module('incise.mellum_workflow')
requests = []
for name in ['mellum_hermes_normal_v32_full_20261204', 'mellum_hermes_normal_independent4_v35_20261204']:
    plan = read(root / 'bench' / (name + '_plan.json'))
    for case in plan['cases']:
        for number, step in enumerate(case['turns'], 1):
            requests.append({'id': f'{name}:{case["id"]}:{number}', 'prompt': step['prompt']})
assert len(requests) == 144
baseline = '18cdbee2'
with tempfile.TemporaryDirectory(prefix='incise-explicit-task-reach-') as temp:
    modules = []
    for source in ['mellum_literal_plan', 'mellum_workflow']:
        file = Path(temp) / (source + '.py')
        file.write_bytes(subprocess.check_output(['git', 'show', baseline + ':plugins/hermes/' + source + '.py']))
        spec = importlib.util.spec_from_file_location('incise.before_' + source, file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    before, before_workflow = modules
    changed, guard_changed = [], []
    for request in requests:
        left, right = before.atomic_literal(request['prompt']), after.atomic_literal(request['prompt'])
        if left != right:
            changed.append({**request, 'before': left, 'after': right})
        args = {'path': 'studio.md', 'action': 'append', 'text': '- [ ] Sweep floor'}
        left = before_workflow.argument_remedy(request['prompt'], 'section_edit', args)
        right = workflow.argument_remedy(request['prompt'], 'section_edit', args)
        if left != right:
            guard_changed.append({**request, 'before': left, 'after': right})
assert len(changed) == len(guard_changed) == 2
assert all(':task-add--s' in row['id'] for row in changed + guard_changed)
assert all(row['before'] is None and row['after']['checked'] is False for row in changed)
assert all(row['before'] is None and 'list_edit' in row['after'] for row in guard_changed)
pi_path = Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')
pi = read(pi_path)
assert len(pi['source_sha256']) == 138 and all(sha(p) == h for p, h in pi['source_sha256'].items())
assert sha(pi['binary']) == pi['binary_sha256']
sys.path.insert(0, 'bench')
import mellum_kb_audit_v5
pool = Path(pi['results_dir'])
retained = mellum_kb_audit_v5.audit(pi_path.resolve(), pool / 'manual-reply-reviews.json')
assert retained['candidate_gate'] and retained['regraded_trials'] == retained['pass'] == 72
log = Path('/private/tmp/incise-mellum-task-append-tests-v1.log').read_text()
assert log.rstrip().endswith('all checks passed.')
assert sum(line.startswith('  ok ') for line in log.splitlines()) == 1275
shutil.copyfile('/private/tmp/incise-mellum-task-append-tests-v1.log', out / 'hermes-tests-v1.log')
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic explicit checked-state task append and unchanged Pi source bridge;not live recovery or RC.',
    'baseline_commit': baseline, 'requests_checked': 144, 'changed': changed,
    'section_guard_changed': guard_changed, 'unchanged_request_results': 142,
    'hermes_assertions': 1275, 'hermes_process_exit': 0,
    'benchmark_impact': 'Targeted live task-append recovery followed by full Hermes composition regression. Parser and section-family refusal change only2 of144 existing Hermes turns. Pi has no model-facing effect:all138 pins and B1 are byte-identical and unchanged grader reproduces72 reviewed passes.',
    'mechanism': 'Own complete Add/Append checked or unchecked quoted task to named list. Real lists/items at one hash resolve unique existing task list and reject duplicate item text. Existing guarded list-add-item preserves marker,spacing,nesting and checked state. Complete explicit-state task requests refuse section_edit even if preparation declines. Existing implicit unchecked task insertion retains defaultfalse.',
    'retained_failure': 'Hermes61 passes15 reviewed cases then uses section-append for task-add,adding a blank and changing tight to loose. Task text/location facts are accurate;factual_pass remainsTrue. Wrong document bytes fail qualification. Raw failure and actual list-reader tight/loose receipts retained,not overwritten or regraded away.',
    'source_sha256': {p: sha(p) for p in ['plugins/hermes/mellum_literal_plan.py',
        'plugins/hermes/mellum_workflow.py', 'plugins/hermes/test_plugin.py']},
    'pi_bridge': {'source_inputs_verified': 138, 'source_sha256': pi['source_sha256'],
        'reviewed_passes_retained': 72, 'raw_workflow_passes': 70, 'declared_adjudications': 2,
        'raw_sha256': sha(pool / 'raw.jsonl'), 'closeout_sha256': sha(pool / 'closeout.json')},
    'prior_claims': 'Old Hermes61 is failed;old future H62/H63 plans and aggregate recipev3 cannot qualify this source. OriginalPi43 and independentPi44 CPU evidence remains historical with old entry metadata. New named protocols/explicit bridges required. Independent5 has zero actual model calls and was not consulted to tune this grammar.',
    'binary_sha256': sha(pi['binary']), 'producer_sha256': sha(__file__),
    'actual_model_calls': 0, 'candidate_gate': False,
}
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'hermes_assertions': 1275, 'requests_checked': 144,
                  'new_bindings': 2, 'new_section_refusals': 2, 'pi_pins_unchanged': 138, 'candidate_gate': False}))
