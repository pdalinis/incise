"""Re-audit full host regressions using the declared Hermes v8 auditor.

Successor of v6: full Hermes26 preregisters v8, so its joint entry check must
reproduce v8 rather than the historical hard-coded v5. All existing full-run,
case, threshold, source, contract and JSON seed-key checks remain unchanged.
This is an independent-cohort entry gate, not release qualification.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from mellum_kb_audit_v5 import audit as pi_audit
from mellum_kb_contract_audit_v1 import audit as contract_audit
from mellum_hermes_normal_audit_v8 import audit as hermes_audit

ROOT = Path(__file__).resolve().parents[1]


def build(pi_plan_path, hermes_plan_path):
    pi_plan = json.loads(pi_plan_path.read_text())
    hermes_plan = json.loads(hermes_plan_path.read_text())
    auditor = 'bench/mellum_hermes_normal_audit_v8.py'
    assert hermes_plan['auditor'] == auditor, 'Use the preregistered component auditor'
    assert hermes_plan['source_sha256'][auditor] == hashlib.sha256((Path(__file__).parent/'mellum_hermes_normal_audit_v8.py').read_bytes()).hexdigest(), 'Auditor drift'
    assert len(pi_plan['tasks']) == 28 and pi_plan['seeds'] == [0, 1]
    assert len(hermes_plan['cases']) == 64
    assert sum(len(c['turns']) for c in hermes_plan['cases']) == 72
    assert {c.get('seed') for c in hermes_plan['cases']} == {0, 1}
    assert any(len(c['turns']) > 1 for c in hermes_plan['cases'])
    pi_pool = ROOT / pi_plan['results_dir']
    hermes_pool = ROOT / hermes_plan['results']['live']
    paths = [pi_pool/'manual-reply-reviews.json', pi_pool/'verification.json',
             pi_pool/'workflow-verification.json', pi_pool/'contract-verification.json',
             hermes_pool/'manual-reply-reviews.json', hermes_pool/'verification.json']
    for path in paths:
        assert path.is_file(), f'Not ready: {path.relative_to(ROOT)}'
    pi = pi_audit(pi_plan_path, paths[0])
    contract = contract_audit(pi_plan_path)
    hermes = hermes_audit(hermes_plan_path, 'live', paths[4])
    assert pi['regraded_trials'] == 56 and hermes['n'] == 72
    assert pi['candidate_gate'] and contract['contract_gate'] and hermes['candidate_gate']
    assert not pi['incorrect_changed'] and not pi['pending_reply_reviews']
    assert all(r['pass'] for r in pi['cases'] if r['family'] == 'policy')
    assert all(not r['incorrect_changed'] and not r['unexpected_changes'] for r in hermes['cases'])
    for result in [pi, hermes]:
        assert all(v['pass']/v['n'] >= .90 for v in result['families'].values())
        assert all(v['pass']/v['n'] >= .90 for v in result['seeds'].values())
    stored_pi = json.loads(paths[2].read_text())
    stored_contract = json.loads(paths[3].read_text())
    stored_hermes = json.loads(paths[5].read_text())
    for computed, stored, keys in [
        (pi, stored_pi, ['regraded_trials', 'pass', 'cases', 'families', 'seeds', 'candidate_gate']),
        (contract, stored_contract, ['n', 'cases', 'contract_gate']),
        (hermes, stored_hermes, ['n', 'cases', 'candidate_gate'])]:
        for key in keys:
            value = computed[key]
            if key == 'seeds':
                assert set(value) == {0, 1} and all(type(seed) is int for seed in value)
                assert set(stored[key]) == {'0', '1'}
                value = {str(seed): counts for seed, counts in value.items()}
            assert value == stored[key], f'Stored audit does not reproduce: {key}'
    combined_pi = json.loads(paths[1].read_text())
    assert combined_pi['candidate_gate'] and combined_pi['contract_gate']
    return {'at': datetime.now(timezone.utc).isoformat(),
            'scope': 'Both full development regressions re-audited at current source/binary pins. Entry gate for model-unexposed independent content only; not a release qualification.',
            'candidate_gate': True,
            'pi': {'n': 56, 'pass': pi['pass'], 'plan': str(pi_plan_path.relative_to(ROOT))},
            'hermes': {'n': 72, 'pass': hermes['pass'], 'plan': str(hermes_plan_path.relative_to(ROOT))},
            'evidence_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [pi_plan_path, hermes_plan_path, *paths]},
            'gate_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pi-plan', type=Path, required=True)
    parser.add_argument('--hermes-plan', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists(), 'Never replace an entry gate'
    report = build(args.pi_plan.resolve(), args.hermes_plan.resolve())
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
