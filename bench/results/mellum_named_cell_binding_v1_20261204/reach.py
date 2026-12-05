"""Compare old/new complete assignment grammars without any model calls."""
from pathlib import Path
import datetime
import hashlib
import importlib
import json
import subprocess
import sys
import tempfile
import types

root = Path.cwd()
out = Path(__file__).parent
baseline = '104f6587'
requests = []
for name in ['mellum_pi_kb_regression_v20_full_20261204', 'mellum_pi_kb_independent4_v21_20261204']:
    plan = json.loads((root / 'bench' / (name + '_plan.json')).read_text())
    cases = {c['id']: c for c in json.loads(Path(plan['cases']).read_text())['cases']}
    for seed in plan['seeds']:
        for task in plan['tasks']:
            requests.append({'id': f'{name}:{task}--s{seed}', 'prompt': cases[task]['instruction']})
for name in ['mellum_hermes_normal_v32_full_20261204', 'mellum_hermes_normal_independent4_v35_20261204']:
    plan = json.loads((root / 'bench' / (name + '_plan.json')).read_text())
    for case in plan['cases']:
        for turn, value in enumerate(case['turns'], 1):
            requests.append({'id': f'{name}:{case["id"]}:{turn}', 'prompt': value['prompt']})
assert len(requests) == 272
with tempfile.TemporaryDirectory(prefix='incise-named-reach-') as temp:
    temp = Path(temp)
    old = temp / 'before.ts'
    old.write_bytes(subprocess.check_output(['git', 'show', baseline + ':plugins/pi/extension/mellum-table.ts']))
    data = temp / 'requests.json'
    data.write_text(json.dumps(requests))
    script = temp / 'compare.mjs'
    script.write_text('''import {readFileSync} from 'node:fs';
const before = await import(process.argv[2]);
const after = await import(process.argv[3]);
const rows = JSON.parse(readFileSync(process.argv[4], 'utf8'));
console.log(JSON.stringify(rows.map(r => ({...r, before:before.literalAssignment(r.prompt) ?? null, after:after.literalAssignment(r.prompt) ?? null}))));
''')
    results = json.loads(subprocess.check_output(['node', '--experimental-strip-types', str(script), old.as_uri(),
        (root / 'plugins/pi/extension/mellum-table.ts').as_uri(), str(data)], text=True))
package = types.ModuleType('incise')
package.__path__ = [str(root / 'plugins/hermes')]
sys.modules['incise'] = package
hermes = importlib.import_module('incise.mellum_table')
for row in results:
    py = hermes.literal_assignment(row['prompt'])
    if py is not None:
        py['preserveLabel'] = py.pop('preserve_label')
    assert py == row['after'], row['id']
changed = [r for r in results if r['before'] != r['after']]
assert len(changed) == 4 and all(':material-pipe--s' in r['id'] for r in changed)
assert all(r['before'] is None and r['after']['identity'] == 'material' for r in changed)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic old/new request-grammar reach only. No model accuracy or live recovery claim.',
    'baseline_commit': baseline, 'benchmark_impact': 'Targeted live remeasurement required for complete identity-first assignments; full frozen-source regressions and new independent qualification still required before RC.',
    'requests_checked': 272, 'cross_host_parser_parity': True, 'changed': changed,
    'unchanged_request_results': len(results) - len(changed),
    'mechanism': 'Route identity-first complete assignments through existing exact-model literalAssignment binding. Actual tables and unfiltered rows must share one hash; naming column and row must resolve uniquely. Copy stored selector without changing caller source arguments or replacement values.',
    'retained_contract': 'No Rust/core/CLI/public schema/refusal changes. Default and other-model routing remain unchanged. No automatic escaping of table_get/filter or table_edit/where arguments.',
    'prior_claims': 'Pi20/Hermes32 full passes remain at their earlier frozen source. Independent Pi21 fails 2/3 recorded cases with a missing edit and false completion. Independent4 is model-exposed. No historical result or plan is repinned.',
    'source_sha256': {str(p): sha(p) for p in [Path('plugins/pi/extension/mellum-table.ts'), Path('plugins/hermes/mellum_table.py'), Path('plugins/pi/test/mellum-table.test.ts'), Path('plugins/pi/test/prepared-writes.test.ts'), Path('plugins/hermes/test_plugin.py')]},
    'producer_sha256': sha(__file__), 'actual_model_calls': 0, 'candidate_gate': False,
}
path = out / 'reach.json'
assert not path.exists()
path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['requests_checked', 'cross_host_parser_parity', 'unchanged_request_results', 'actual_model_calls', 'candidate_gate']}))
