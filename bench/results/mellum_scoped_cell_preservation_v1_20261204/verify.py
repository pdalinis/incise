"""Compare Hermes request reach and retain Pi40 only through unchanged sources."""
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
after = importlib.import_module('incise.mellum_table')
requests = []
for name in ['mellum_hermes_normal_v32_full_20261204', 'mellum_hermes_normal_independent4_v35_20261204']:
    plan = read(root / 'bench' / (name + '_plan.json'))
    for case in plan['cases']:
        for number, step in enumerate(case['turns'], 1):
            requests.append({'id': f'{name}:{case["id"]}:{number}', 'prompt': step['prompt']})
assert len(requests) == 144
baseline = '028edbe0'
names = ['literal_row_add', 'literal_cell', 'literal_cells', 'literal_assignment', 'literal_row_cell']
with tempfile.TemporaryDirectory(prefix='incise-scoped-cell-reach-') as temp:
    old = Path(temp) / 'before.py'
    old.write_bytes(subprocess.check_output(['git', 'show', baseline + ':plugins/hermes/mellum_table.py']))
    spec = importlib.util.spec_from_file_location('incise.before_table', old)
    before = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(before)
    match = lambda module, prompt, funcs: next((value for name in funcs
        if (value := getattr(module, name)(prompt)) is not None), None)
    changed = []
    for request in requests:
        left = match(before, request['prompt'], names)
        right = match(after, request['prompt'], names + ['literal_scoped_cell'])
        if left != right:
            changed.append({**request, 'before': left, 'after': right})
assert len(changed) == 2 and all(':scoped-identity--s' in row['id'] for row in changed)
assert all(row['before'] is None and row['after']['protected_column'] == 'Quantity'
           and row['after']['protected_table'] == 'Loan stock' for row in changed)
pi_path = Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')
pi = read(pi_path)
assert len(pi['source_sha256']) == 138 and all(sha(p) == h for p, h in pi['source_sha256'].items())
assert sha(pi['binary']) == pi['binary_sha256']
sys.path.insert(0, 'bench')
import mellum_kb_audit_v5
pool = Path(pi['results_dir'])
retained = mellum_kb_audit_v5.audit(pi_path.resolve(), pool / 'manual-reply-reviews.json')
assert retained['candidate_gate'] and retained['regraded_trials'] == retained['pass'] == 72
log = Path('/private/tmp/incise-mellum-scoped-cell-tests-v2.log').read_text()
assert log.rstrip().endswith('all checks passed.')
checks = sum(line.startswith('  ok ') for line in log.splitlines())
shutil.copyfile('/private/tmp/incise-mellum-scoped-cell-tests-v1.log', out / 'hermes-tests-v1.log')
shutil.copyfile('/private/tmp/incise-mellum-scoped-cell-tests-v2.log', out / 'hermes-tests-v2.log')
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic complete scoped cell binding and unchanged Pi source bridge only;not live recovery or RC.',
    'baseline_commit': baseline, 'requests_checked': 144, 'changed': changed,
    'unchanged_request_results': 142, 'hermes_assertions': checks, 'hermes_process_exit': 0,
    'benchmark_impact': 'Targeted live recovery followed by composition-wide Hermes regression. New complete request ownership changes2 of144 existing Hermes turns. Existing general table binding behavior is unchanged when exact_identity and preservation fields are absent. Pi has no model-facing effect;all138 pins and B1 remain identical and unchanged grader reproduces72 reviewed passes.',
    'mechanism': 'Complete scoped update with explicit identity and preservation. Actual tables reader must resolve a unique target and distinct protected table; protected column must exist uniquely and differ from output. Same-hash unfiltered rows resolve exact explicit identity column only,never another column or generic Name fallback. Unique row and output required. Existing hash-guarded table-update-cell and final checker perform one mutation;identity column may not change under preserve_label.',
    'limitations': ['Bounded complete sentence grammar,not universal English understanding.',
        'Developer knows exposed failure; fresh independent5 remains model-unexposed and is not used for tuning.',
        'No Pi behavior change;new binding is Hermes-specific.',
        'Exact-native-patch corruption guard retained; old deterministic reproduction belongs to its earlier source.',
        'Hermes58 first seed passed but second made no edit and falsely claimed success. No damage occurred;failed cohort remains failed. Hermes59 CPU stopped5/72,exit130;no actual59 calls or focused entry gate.'],
    'source_sha256': {p: sha(p) for p in ['plugins/hermes/mellum_table.py',
        'plugins/hermes/safe_routed.py', 'plugins/hermes/test_plugin.py', 'plugins/hermes/markdown_guard.py']},
    'pi_bridge': {'source_inputs_verified': 138, 'source_sha256': pi['source_sha256'],
        'reviewed_passes_retained': 72, 'raw_workflow_passes': 70, 'declared_adjudications': 2,
        'raw_sha256': sha(pool / 'raw.jsonl'), 'closeout_sha256': sha(pool / 'closeout.json')},
    'binary_sha256': sha(pi['binary']), 'producer_sha256': sha(__file__),
    'actual_model_calls': 0, 'candidate_gate': False,
}
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'hermes_assertions': checks, 'hermes_requests': 144,
                  'changed': len(changed), 'pi_pins_unchanged': 138, 'candidate_gate': False}))
