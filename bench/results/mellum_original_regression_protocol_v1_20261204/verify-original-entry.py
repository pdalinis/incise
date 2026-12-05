"""Require the entire current-source original pair before independent5 model calls."""
from pathlib import Path
import datetime
import hashlib
import json

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths = [('pi', Path('bench/results/mellum_pi_kb_regression_v41_original_20261204'), 56),
         ('hermes', Path('bench/results/mellum_hermes_normal_v56_original_20261204_live'), 72)]
proofs, counts = {}, {}
for host, folder, expected in paths:
    closeout = json.loads((folder / 'closeout.json').read_text())
    verified = json.loads((folder / 'verification.json').read_text())
    assert closeout['n'] == closeout['pass'] == closeout['manual_reviews'] == expected and closeout['process_exit'] == 0
    assert verified['candidate_gate'] and verified['pass'] == expected
    counts[host] = {'n': expected, 'pass': expected}
    for name in ['closeout.json', 'verification.json']:
        proofs[str(folder / name)] = sha(folder / name)
studio = Path('bench/results/mellum_studio_paired_regression_v1_20261204.json')
prior = json.loads(studio.read_text())
assert prior['candidate_gate'] and all(sha(p) == h for p, h in prior['evidence_sha256'].items())
proofs[str(studio)] = sha(studio)
freeze = json.loads(Path('bench/results/mellum_original_regression_freeze_v1_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Completed current-source original Atlas pair,following complete Studio pair. Exposed development regressions only;entry to independent5,not fresh or globalRC qualification.',
          **counts, 'evidence_sha256': proofs, 'source_union_verified': len(freeze['source_union_sha256']),
          'candidate_gate': True, 'release_candidate_gate': False, 'producer_sha256': sha(__file__)}
with Path('bench/results/mellum_original_paired_regression_v1_20261204.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
