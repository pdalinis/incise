"""Conjoin all preregistered current-source cohorts without changing their graders."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'bench'))
import mellum_kb_audit_v5 as pi_workflow
import mellum_kb_contract_audit_v1 as pi_contract
import mellum_hermes_normal_audit_v8 as hermes_v8
import mellum_hermes_normal_audit_v9 as hermes_v9

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
canonical = lambda value: json.loads(json.dumps(value))
components = [
    ('studio', 'pi', 'bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json', 72, 72),
    ('studio', 'hermes-v9', 'bench/mellum_hermes_normal_v61_studio_20261204_plan.json', 72, 72),
    ('original', 'pi', 'bench/mellum_pi_kb_regression_v43_original_20261204_plan.json', 56, 56),
    ('original', 'hermes-v8', 'bench/mellum_hermes_normal_v62_original_20261204_plan.json', 72, 64),
    ('independent5', 'pi', 'bench/mellum_pi_kb_independent5_v44_20261204_plan.json', 72, 72),
    ('independent5', 'hermes-v9', 'bench/mellum_hermes_normal_independent5_v63_20261204_plan.json', 72, 72),
]
freeze_paths = [Path(p) for p in [
    'bench/results/mellum_studio_regression_freeze_v11_20261204.json',
    'bench/results/mellum_original_regression_freeze_v2_20261204.json',
    'bench/results/mellum_independent5_qualification_freeze_v2_20261204.json']]
for path in freeze_paths:
    freeze = read(path)
    assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
    assert all(sha(p) == h for p, h in freeze['plans_sha256'].items())
output = Path('bench/results/mellum_model_qualification_v5_20261204.json')
assert not output.exists(), 'Never replace a qualification result.'
evidence = {str(p): sha(p) for p in freeze_paths}
results = {}


def compare(computed, path, keys):
    stored = read(path)
    for key in keys:
        assert canonical(computed[key]) == stored[key], (str(path), key)
    evidence[str(path)] = sha(path)


for population, host, plan_name, turns, groups in components:
    planpath = Path(plan_name)
    plan = read(planpath)
    pool = Path(plan['results_dir'] if host == 'pi' else plan['results']['live'])
    closeout = read(pool / 'closeout.json')
    assert closeout['n'] == closeout['pass'] == closeout['manual_reviews'] == turns
    assert closeout['process_exit'] == 0 and closeout['component_candidate_gate'] is True
    assert closeout['raw_sha256'] == sha(pool / 'raw.jsonl')
    reviews = pool / 'manual-reply-reviews.json'
    assert len(read(reviews)) == turns
    if host == 'pi':
        assert len(plan['tasks']) * len(plan['seeds']) == turns
        checked = pi_workflow.audit(planpath.resolve(), reviews)
        contract = pi_contract.audit(planpath.resolve())
        assert checked['regraded_trials'] == checked['pass'] == contract['n'] == turns
        assert checked['candidate_gate'] and contract['contract_gate']
        assert not checked['incorrect_changed'] and not checked['pending_reply_reviews']
        compare(checked, pool / 'workflow-verification.json',
                ['regraded_trials', 'pass', 'cases', 'families', 'seeds', 'candidate_gate'])
        compare(contract, pool / 'contract-verification.json', ['n', 'cases', 'contract_gate'])
        cpu = read(pool / 'cpu-dispatch-verification.json')
        assert cpu['n'] == cpu['mechanical_pass'] == turns and cpu['actual_model_calls'] == 0
        assert cpu['plan_sha256'] == sha(planpath) and cpu['source_pins_match']
        evidence[str(pool / 'cpu-dispatch-verification.json')] = sha(pool / 'cpu-dispatch-verification.json')
    else:
        assert len(plan['cases']) == groups and sum(len(c['turns']) for c in plan['cases']) == turns
        baseline = hermes_v8.audit(planpath.resolve(), 'live', reviews)
        if host == 'hermes-v9':
            targets = Path(plan['ambiguity_targets'])
            checked = hermes_v9.audit(planpath.resolve(), 'live', reviews, targets)
            compare(baseline, pool / 'verification-v8.json', ['n', 'pass', 'cases', 'families', 'seeds', 'candidate_gate'])
            evidence[str(targets)] = sha(targets)
        else:
            checked = baseline
        assert checked['n'] == checked['pass'] == turns and checked['execution_gate'] and checked['candidate_gate']
        assert all(not c['incorrect_changed'] and not c['unexpected_changes'] for c in checked['cases'])
        cpu_summary = read(Path(plan['results']['cpu']) / 'summary.json')
        cpu = read(Path(plan['results']['cpu']) / 'verification.json')
        assert cpu_summary['recorded_turns'] == cpu['n'] == cpu['pass'] == turns
        assert cpu_summary['stopped'] is None and cpu_summary['actual_provider_requests'] == 0
        assert cpu['execution_gate'] and not cpu['candidate_gate']
        compare(checked, pool / 'verification.json', ['n', 'pass', 'cases', 'families', 'seeds', 'execution_gate', 'candidate_gate'])
        evidence[str(Path(plan['results']['cpu']) / 'verification.json')] = sha(Path(plan['results']['cpu']) / 'verification.json')
        if population == 'original':
            assert closeout['resumed_turns'] == 8
    assert len(checked['cases']) == turns and all(c['pass'] for c in checked['cases'])
    assert all(v['pass'] / v['n'] >= .9 for v in checked['families'].values())
    assert all(v['pass'] / v['n'] >= .9 for v in checked['seeds'].values())
    assert all(c['pass'] for c in checked['cases'] if c['family'] == 'policy')
    assert read(pool / 'verification.json')['candidate_gate']
    if population == 'independent5':
        assert plan['seeds'] == [6, 7] if host == 'pi' else {c['seed'] for c in plan['cases']} == {6, 7}
        assert sha(plan['corpus_freeze']) == plan['corpus_freeze_sha256']
        evidence[plan['corpus_freeze']] = sha(plan['corpus_freeze'])
    for path in [planpath, pool / 'closeout.json', pool / 'verification.json', reviews, pool / 'raw.jsonl']:
        evidence[str(path)] = sha(path)
    results.setdefault(population, {})['pi' if host == 'pi' else 'hermes'] = {
        'turns': turns, 'case_groups': groups, 'pass': turns,
        'families': checked['families'], 'seeds': checked['seeds'],
        'adjudications': closeout.get('workflow_adjudications', closeout.get('adjudications', 0))}

for name in ['bench/results/mellum_studio_paired_regression_v1_20261204.json',
             'bench/results/mellum_original_paired_regression_v1_20261204.json']:
    gate = read(name)
    assert gate['candidate_gate'] and all(sha(p) == h for p, h in gate['evidence_sha256'].items())
    evidence[name] = sha(name)
freeze = read(freeze_paths[-1])
assert len(freeze['source_union_sha256']) == 213
for population in results.values():
    assert population['pi']['pass'] / population['pi']['turns'] >= .95
    assert population['hermes']['pass'] / population['hermes']['turns'] >= .95
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Model qualification at the unchanged measured preview.1 source/binary before version metadata changes. Existing preregistered graders and strict first-failure cohorts only. Not globalRC without final metadata/source bridge,packages,docs/site,platform CI and publication.',
          'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
          'model_qualification_gate': True, 'release_candidate_gate': False,
          'populations': results, 'scored_turns_total_for_traceability': 416, 'case_groups_total': 408,
          'sampling_limits': 'Totals are not a pooled accuracy estimate. Studio and Atlas are exposed development regressions. Independent5 has new content/wording,developer awareness and repeated seeds6/7 shared across hosts;not blinded or416 independent samples.',
          'source_union_verified': 213, 'incorrect_changed_documents': [],
          'evidence_sha256': evidence, 'recipe_sha256': sha(__file__),
          'retained_failures': 'All historical failures and operator-invalid pools remain unchanged and excluded from success claims,including Pi37 metadata corruption and false count preservation. No incomplete pool is treated as a pass.'}
with output.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report, indent=2))
