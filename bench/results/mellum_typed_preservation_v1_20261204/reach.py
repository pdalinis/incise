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
baseline = '6ee48852'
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
    old.write_bytes(subprocess.check_output(['git', 'show', baseline + ':plugins/pi/extension/mellum-typed.ts']))
    data = temp / 'requests.json'
    data.write_text(json.dumps(requests))
    script = temp / 'compare.mjs'
    script.write_text('''import {readFileSync} from 'node:fs';
const before = await import(process.argv[2]);
const after = await import(process.argv[3]);
const rows = JSON.parse(readFileSync(process.argv[4], 'utf8'));
console.log(JSON.stringify(rows.map(r => ({...r, before:before.typedLiteral(r.prompt) ?? null, after:after.typedLiteral(r.prompt) ?? null}))));
''')
    results = json.loads(subprocess.check_output(['node', '--experimental-strip-types', str(script), old.as_uri(),
        (root / 'plugins/pi/extension/mellum-typed.ts').as_uri(), str(data)], text=True))
package = types.ModuleType('incise')
package.__path__ = [str(root / 'plugins/hermes')]
sys.modules['incise'] = package
hermes = importlib.import_module('incise.mellum_typed')
for row in results:
    if row['before'] != row['after']:
        py = hermes.literal(row['prompt'])
        if py is not None:
            py['valueType'] = py.pop('value_type')
            if 'preserve_key' in py: py['preserveKey'] = py.pop('preserve_key')
        expected = {k:v for k,v in row['after'].items() if k != 'explicitFrontmatter'}
        assert py == expected, row['id']
changed = [r for r in results if r['before'] != r['after']]
assert len(changed) == 4 and all(':metadata-nested--s' in r['id'] for r in changed)
assert all(r['before'] is None and r['after']['key'] == 'kiln.ready' and r['after']['preserveKey'] == 'kiln.count' for r in changed)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic old/new request-grammar reach only. No model accuracy or live recovery claim.',
    'baseline_commit': baseline, 'benchmark_impact': 'Targeted live remeasurement required for typed assignment with explicit key preservation; full frozen-source regressions and new independent qualification still required before RC.',
    'requests_checked': 272, 'cross_host_changed_request_parity': True, 'changed': changed,
    'unchanged_request_results': len(results) - len(changed),
    'mechanism': 'Own complete Set/Update/Change typed key assignment with optional without-changing protected key. Both key paths must resolve uniquely through actual keys reader at the same input hash. Same or overlapping key paths, missing/duplicate protected key, extra or conditional intent, malformed quotes and stale writes decline. Existing exact guarded typed setter changes one key only; existing native completion avoids an unnecessary continuation. Typed request remedy blocks mutations to the protected key. No core,CLI,public schema or refusal text changes.',
    'retained_contract': 'Exact Mellum opt-in only; default/other-model routes unchanged. Existing typed assignment match outputs remain identical. New operator synonym and optional preservation are prospective model-facing changes, requiring targeted live recovery and final full/fresh qualification.',
    'prior_claims': 'Pi37 CPU72 passes; actual31 pass then metadata-nested--s4 sets count null and falsely reports unchanged. Negative review and stopped exit1 retained. Hermes52 CPU/live never started. Previous full/independent failures stay failures; historical package proof predates change.',
    'source_sha256': {str(p): sha(p) for p in [Path('plugins/pi/extension/mellum-typed.ts'), Path('plugins/hermes/mellum_typed.py'), Path('plugins/pi/test/mellum-typed.test.ts'), Path('plugins/pi/test/prepared-writes.test.ts'), Path('plugins/hermes/test_plugin.py')]},
    'producer_sha256': sha(__file__), 'actual_model_calls': 0, 'candidate_gate': False,
}
path = out / 'reach.json'
assert not path.exists()
path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['requests_checked', 'cross_host_changed_request_parity', 'unchanged_request_results', 'actual_model_calls', 'candidate_gate']}))
