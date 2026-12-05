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
baseline = 'e74ff1ff'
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
    old.write_bytes(subprocess.check_output(['git', 'show', baseline + ':plugins/pi/extension/literal-requests.ts']))
    data = temp / 'requests.json'
    data.write_text(json.dumps(requests))
    script = temp / 'compare.mjs'
    script.write_text('''import {readFileSync} from 'node:fs';
const before = await import(process.argv[2]);
const after = await import(process.argv[3]);
const rows = JSON.parse(readFileSync(process.argv[4], 'utf8'));
console.log(JSON.stringify(rows.map(r => ({...r, before:before.literalRequest(r.prompt) ?? null, after:after.literalRequest(r.prompt) ?? null}))));
''')
    results = json.loads(subprocess.check_output(['node', '--experimental-strip-types', str(script), old.as_uri(),
        (root / 'plugins/pi/extension/literal-requests.ts').as_uri(), str(data)], text=True))
package = types.ModuleType('incise')
package.__path__ = [str(root / 'plugins/hermes')]
sys.modules['incise'] = package
hermes = importlib.import_module('incise.mellum_literal_plan')
for row in results:
    if row['before'] != row['after']:
        py = hermes.atomic_literal(row['prompt'])
        if py is not None and 'preserve_list' in py:
            py['preserveList'] = py.pop('preserve_list')
        assert py == row['after'], row['id']
changed = [r for r in results if r['before'] != r['after']]
assert len(changed) == 4 and all(':task-uncheck--s' in r['id'] for r in changed)
assert all(r['before'] is None and r['after']['kind'] == 'set-checked' and r['after']['checked'] is False for r in changed)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic old/new request-grammar reach only. No model accuracy or live recovery claim.',
    'baseline_commit': baseline, 'benchmark_impact': 'Targeted live remeasurement required for scoped checkbox state with a distinct protected list; full frozen-source regressions and new independent qualification still required before RC.',
    'requests_checked': 272, 'cross_host_changed_request_parity': True, 'changed': changed,
    'unchanged_request_results': len(results) - len(changed),
    'mechanism': 'Own complete Make quoted-item checked/unchecked under list; leave another list alone requests. Resolve unique selected list and distinct protected list from actual lists. Preservation labels may omit a trailing generic tasks/checklist/list noun,with ambiguity declined. Resolve the exact item only within the selected list and require matching lists/items hashes before the guarded setter. No caller-argument repair.',
    'retained_contract': 'No Rust/core/CLI/public schema/refusal changes. Default and other-model routing remain unchanged. No automatic repair of caller-authored task selectors.',
    'prior_claims': 'Pi25 passes seven then fails unchanged-file scoped uncheck with length-finished tool-call batch,turn cap and no reply. Hermes39 CPU intentionally stopped19/72. Focused Pi24/Hermes38 check results remain at earlier source. Old plans and pools unchanged; Studio exposed,not fresh.',
    'source_sha256': {str(p): sha(p) for p in [Path('plugins/pi/extension/literal-requests.ts'), Path('plugins/pi/extension/literal-binding.ts'), Path('plugins/hermes/mellum_literal_plan.py'), Path('plugins/pi/test/literal-requests.test.ts'), Path('plugins/pi/test/prepared-writes.test.ts'), Path('plugins/hermes/test_plugin.py')]},
    'producer_sha256': sha(__file__), 'actual_model_calls': 0, 'candidate_gate': False,
}
path = out / 'reach.json'
assert not path.exists()
path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['requests_checked', 'cross_host_changed_request_parity', 'unchanged_request_results', 'actual_model_calls', 'candidate_gate']}))
