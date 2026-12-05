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
baseline = '194306a1'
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
assert len(changed) == 4 and all(':validation-promote--s' in r['id'] for r in changed)
assert all(r['before'] is None and r['after']['kind'] == 'set-level' and r['after']['requiredDescendant'] == 'Witness' for r in changed)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Deterministic old/new request-grammar reach only. No model accuracy or live recovery claim.',
    'baseline_commit': baseline, 'benchmark_impact': 'Targeted live remeasurement required for named-descendant subtree promotion; full frozen-source regressions and new independent qualification still required before RC.',
    'requests_checked': 272, 'cross_host_changed_request_parity': True, 'changed': changed,
    'unchanged_request_results': len(results) - len(changed),
    'mechanism': 'Own complete Move section up to heading level N,moving its named subsection together with it requests. Bind one unique parent and named descendant from actual Incise outline at one hash. A private numeric-level outline parser preserves semantic ancestry even when Markdown levels are skipped. Verify requested level is genuinely upward,then use one existing section-set-level with subtree=true and verified completion. Missing/ambiguous descendant,non-upward move,conditional clauses,extra intent or stale observations decline preparation. Numeric enrichment is used only for this new Mellum request form.',
    'retained_contract': 'No Rust/core/CLI/public schema/refusal changes. Exact Mellum opt-in only. Existing global outline parser and all other model/default routes retain behavior; existing simple set-level grammar remains unchanged.',
    'prior_claims': 'Pi35 passes21 then validation-promote--s4 produces duplicate empty Witness/Validation headings and wrong hierarchy claim. Incorrect changed document/factual failure retained despite actual checker. This request had passed once at earlier source;no pass carried forward. Hermes49 never started. Full source-specific,fresh and package qualification remain required.',
    'source_sha256': {str(p): sha(p) for p in [Path('plugins/pi/extension/literal-requests.ts'), Path('plugins/pi/extension/safe-routed.ts'), Path('plugins/hermes/mellum_literal_plan.py'), Path('plugins/pi/extension/literal-binding.ts'), Path('plugins/pi/test/literal-binding.test.ts'), Path('plugins/pi/test/literal-requests.test.ts'), Path('plugins/pi/test/prepared-writes.test.ts'), Path('plugins/hermes/test_plugin.py')]},
    'producer_sha256': sha(__file__), 'actual_model_calls': 0, 'candidate_gate': False,
}
path = out / 'reach.json'
assert not path.exists()
path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['requests_checked', 'cross_host_changed_request_parity', 'unchanged_request_results', 'actual_model_calls', 'candidate_gate']}))
