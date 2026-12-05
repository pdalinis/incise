"""Verify nested task grammar reach and unchanged refusal reach and unchanged Pi sources."""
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
baseline = '783a4735'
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
assert len(changed) == 2 and not guard_changed
assert all(':task-remove-child--s' in row['id'] for row in changed)
assert all(row['before'] is None and row['after']['nested'] for row in changed)
pi_path = Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')
pi = read(pi_path)
assert len(pi['source_sha256']) == 138 and all(sha(p) == h for p, h in pi['source_sha256'].items())
assert sha(pi['binary']) == pi['binary_sha256']
sys.path.insert(0, 'bench')
import mellum_kb_audit_v5
pool = Path(pi['results_dir'])
retained = mellum_kb_audit_v5.audit(pi_path.resolve(), pool / 'manual-reply-reviews.json')
assert retained['candidate_gate'] and retained['regraded_trials'] == retained['pass'] == 72
logpath = Path('/private/tmp/incise-mellum-nested-preservation-tests-v3.log')
log = logpath.read_text()
assert log.rstrip().endswith('all checks passed.')
assert not any(line.startswith('  FAIL') for line in log.splitlines())
assertions = sum(line.startswith('  ok ') for line in log.splitlines())
shutil.copyfile(logpath, out / 'hermes-tests-v3.log')
shutil.copyfile('/private/tmp/incise-mellum-nested-preservation-tests-v1.log', out / 'hermes-tests-v1-failed.log')
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic nested leaf-task removal with named preservation;not live recovery or RC.',
    'baseline_commit': baseline, 'requests_checked': 144, 'changed': changed,
    'section_guard_changed': guard_changed, 'unchanged_request_results': 142,
    'hermes_assertions': assertions, 'hermes_process_exit': 0,
    'benchmark_impact': 'Targeted live nested-task recovery followed by full Hermes composition regression. Complete literal parser changes only2 of144 existing Hermes turns. Existing family refusal unchanged. Pi has no model-facing effect:all138 pins and B1 are byte-identical and unchanged grader reproduces72 reviewed passes.',
    'mechanism': 'Own complete Delete/Remove nested task from list,retaining/keeping/preserving two distinct items. Actual lists and unfiltered items at one hash must uniquely resolve a nested checkbox leaf and both distinct protected labels. Existing guarded list-remove-item receives plain observed content. Missing/duplicate/protected-equals-target/nonnested/nonleaf/stale inputs refuse preparation or mutation.',
    'tests': 'Exact whole-document bytes for Studio and independent names,asterisk markers,four-space indent and uppercase checked sibling;actual final-hash check;missing/duplicate labels,nonnested and nested nonleaf refusal;external update stale refusal;complete-intent parser boundaries.',
    'test_harness_correction': 'First test run had one failed verification assertion because the new test called adapter.execute directly,which omits host tool_execution postprocessing. Changed new test to use actual tool_execution wrapper. No product change was needed for that assertion. Final suite includes additional independent formatting and nonleaf checks.',
    'retained_failure': 'Hermes65 passes18 reviewed cases then fails nested-task removal with all documents unchanged and false completion. Failed cohort preserved before source change;not resumed or regraded into success.',
    'source_sha256': {p: sha(p) for p in ['plugins/hermes/mellum_literal_plan.py','plugins/hermes/test_plugin.py']},
    'pi_bridge': {'source_inputs_verified':138,'source_sha256': pi['source_sha256'],
        'reviewed_passes_retained':72,'raw_workflow_passes':70,'declared_adjudications':2,
        'raw_sha256':sha(pool/'raw.jsonl'),'closeout_sha256':sha(pool/'closeout.json')},
    'prior_claims': 'Pi40 retained only under exact source bridge. Hermes65 failed and old future protocols cannot qualify changed source. New named focused and full Hermes runs required. Original and independent qualification remain pending. Independent5 has zero actual model calls and was not consulted to tune this grammar.',
    'binary_sha256':sha(pi['binary']),'producer_sha256':sha(__file__),
    'actual_model_calls':0,'candidate_gate':False,
}
with (out/'verification.json').open('x') as stream:
    json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'assertions':assertions,'changed_requests':len(changed),'unchanged_pi_pins':138,'candidate_gate':False}))
