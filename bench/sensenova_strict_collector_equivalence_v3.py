"""Only an explicit strict-wire predicate is added after the HTTPError recorder fix."""
import hashlib
import json
from pathlib import Path

import sensenova_strict_collector_equivalence_v1 as original
import sensenova_strict_collector_equivalence_v2 as previous

ROOT = Path(__file__).resolve().parents[1]


def audit():
    prior = previous.audit()
    hashes = dict(prior['source_sha256'])
    for old, new in [
        ('sensenova_hermes_candidate_strict_prepared_v2.py',
         'sensenova_hermes_candidate_strict_prepared_v3.py'),
        ('sensenova_hermes_candidate_negative_strict_prepared_v3.py',
         'sensenova_hermes_candidate_negative_strict_prepared_v5.py'),
    ]:
        before = (ROOT/'bench'/old).read_text()
        expected = original.replace_once(before, 'from sensenova_hermes_capability_proxy_v2 import CapabilityProxy', 'from sensenova_hermes_capability_proxy_v2 import CapabilityProxy\nfrom sensenova_hermes_strict_wire_v1 import sampling_matches')
        expected = original.replace_once(expected, "all(q['payload'].get(k)==v for k,v in plan['sampling'].items())", "sampling_matches(q['payload'],plan)")
        assert expected == (ROOT/'bench'/new).read_text(), new
        hashes['bench/'+new] = hashlib.sha256((ROOT/'bench'/new).read_bytes()).hexdigest()
    old = ROOT/'bench/sensenova_hermes_candidate_negative_strict_prepared_v4.py'
    new = ROOT/'bench/sensenova_hermes_candidate_negative_strict_prepared_v6.py'
    assert original.replace_once(old.read_text(),
        'import sensenova_hermes_candidate_negative_strict_prepared_v3 as base',
        'import sensenova_hermes_candidate_negative_strict_prepared_v5 as base') == new.read_text()
    hashes[str(new.relative_to(ROOT))] = hashlib.sha256(new.read_bytes()).hexdigest()
    return {'decision': 'PASS strict collector explicit strict-wire delta',
            'source_sha256': hashes, 'model_requests': 0,
            'scope': 'Prior v1/v2 audits plus exact strict-wire predicate import/comparison and wrapper import changes only. All original oracles, native dispatch/repeats, prompts, budgets, resume and reviews unchanged. New predicate admits only the intended true strict flag for named closed-empty write with ordinary tools; all sampler/template values otherwise exact. No native/model pass inferred.'}


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
