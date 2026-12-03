"""Only the capability proxy import changes after the HTTPError recorder fix."""
import hashlib
import json
from pathlib import Path

import sensenova_strict_collector_equivalence_v1 as original

ROOT = Path(__file__).resolve().parents[1]


def audit():
    prior = original.audit()
    hashes = dict(prior['source_sha256'])
    for old, new in [
        ('sensenova_hermes_candidate_strict_prepared_v1.py',
         'sensenova_hermes_candidate_strict_prepared_v2.py'),
        ('sensenova_hermes_candidate_negative_strict_prepared_v1.py',
         'sensenova_hermes_candidate_negative_strict_prepared_v3.py'),
    ]:
        before = (ROOT/'bench'/old).read_text()
        assert original.replace_once(before,
            'from sensenova_hermes_capability_proxy_v1 import CapabilityProxy',
            'from sensenova_hermes_capability_proxy_v2 import CapabilityProxy') == (ROOT/'bench'/new).read_text(), new
        hashes['bench/'+new] = hashlib.sha256((ROOT/'bench'/new).read_bytes()).hexdigest()
    old = ROOT/'bench/sensenova_hermes_candidate_negative_strict_prepared_v2.py'
    new = ROOT/'bench/sensenova_hermes_candidate_negative_strict_prepared_v4.py'
    assert original.replace_once(old.read_text(),
        'import sensenova_hermes_candidate_negative_strict_prepared_v1 as base',
        'import sensenova_hermes_candidate_negative_strict_prepared_v3 as base') == new.read_text()
    hashes[str(new.relative_to(ROOT))] = hashlib.sha256(new.read_bytes()).hexdigest()
    return {'decision': 'PASS strict collector HTTPError-fix import-only delta',
            'source_sha256': hashes, 'model_requests': 0,
            'scope': 'Original v1 audit plus exact collector/wrapper import-only changes. All original oracles, native dispatch/repeats, prompts, budgets, resume and reviews unchanged. Capability helper HTTP400 transport covered separately; no native/model pass inferred.'}


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
