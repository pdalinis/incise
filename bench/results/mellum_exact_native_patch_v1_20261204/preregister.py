"""Prepare a new exposed two-seed Hermes recovery protocol before model calls."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
old = read('bench/mellum_hermes_normal_v54_typed_preservation_20261204_plan.json')
studio = read('bench/mellum_hermes_normal_v55_studio_20261204_plan.json')
name = 'mellum_hermes_normal_v58_exact_patch_20261204'
planpath = Path('bench') / (name + '_plan.json')
old.update(name=name, at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    hypothesis='When a native locator carries a display separator, the exact-patch guard refuses before fuzzy fallback; Mellum recovers through semantic table tools and correctly reports the scoped Owner edit with Quantity and the other table preserved across seeds4/5.',
    benchmark_impact='Composition-wide Hermes live remeasurement required after a new generic-patch refusal. This focused exposed2 is entry only; full Studio,original and independent qualification still required. Pi40 retained only under verified unchanged138-source bridge.',
    cases=[case for case in studio['cases'] if case['source_task_id'] == 'scoped-identity'],
    results={stage: 'bench/results/' + name + '_' + stage for stage in ['cpu', 'live']},
    decision_rule='Both CPU and actual cases must pass unchanged whole-file oracle, structured dispatch, actual child final-hash checks and factual review. No incorrect changed documents or unsupported success/preservation claims. Recovery need not use a prepared operation. No completed-case retry.',
    stopping_rule='CPU2 must pass before actual model calls. Inspect every complete reply, whole-document diff and actual checker receipt before prefix-bound review. Stop first wrong/missing edit,factual/policy/check/runtime/host/cap/wire failure; no product/prompt/seed tuning between cases.',
    scope='Exposed Hermes scoped-identity focused recovery2,seeds4/5,exact Mellum explicit safe-routed only;not full,fresh,or RC.',
    control='Hermes55 four passes then scoped-identity--s4 malformed table and false success via native context_aware fuzzy replacement; retained as failed. Same task bytes,seeds,decoding and grader.',
    prior_attempt={'plan': 'bench/mellum_hermes_normal_v55_studio_20261204_plan.json',
        'reason': 'Real failure; this is a new-source targeted repair trial, not resumption or replacement of failed cohort.'},
    executor_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    limitations=['Exposed failure and content,developer aware; no independent-content claim.',
        'CPU is scripted host dispatch,not model accuracy.',
        'Native unmatched and malformed Markdown patch calls now refuse; Mellum opaque non-replace patch modes refuse even for code. Exact code replacement remains available.',
        'Pi40 retains72 reviewed passes via unchanged138-source bridge; Hermes old passes are historical.',
        'Old original/fresh plans and aggregate recipev2 remain retained but are not qualification for this source.',
        'No source,task,grader or decoding tuning within this cohort. Timing descriptive.'])
old['source_sha256'] = {p: sha(p) for p in old['source_sha256']}
host = Path('/Users/peter/.hermes/installs/6ef7de60be604198/environments/32931e01aa5349e493552b8fa3fb8fb1/workspace')
for p in ['tools/file_tools.py', 'tools/file_operations.py', 'tools/fuzzy_match.py', 'tools/file_operations_common.py']:
    old['host_sha256'][str(host / p)] = sha(host / p)
assert len(old['cases']) == 2 and [c['seed'] for c in old['cases']] == [4, 5]
for key in ['source_sha256', 'fixture_sha256', 'host_sha256']:
    assert all(sha(p) == h for p, h in old[key].items())
with planpath.open('x') as handle:
    json.dump(old, handle, indent=2)
    handle.write('\n')
operator = Path('bench/results/mellum_hermes_normal_v58_operator_v1_20261204')
operator.mkdir()
prior = Path('bench/results/mellum_hermes_normal_v54_operator_v1_20261204')
for filename in ['assess.py', 'review.py', 'inspect-row.py', 'wait-inspect.py', 'closeout.py']:
    text = (prior / filename).read_text().replace('v54_typed_preservation', 'v58_exact_patch').replace('v54_operator', 'v58_operator').replace('mellum-v54-review', 'mellum-v58-review')
    text = text.replace('mellum_typed_preservation_v1_20261204', 'mellum_exact_native_patch_v1_20261204')
    text = text.replace('Hermes54 typed-preservation', 'Hermes58 exact-native-patch')
    (operator / filename).write_text(text)
print(planpath)
