"""Close the complete current-source Studio pair before original model qualification."""
from pathlib import Path
import datetime
import hashlib
import json

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths = ['bench/results/mellum_pi_kb_regression_v40_studio_20261204',
         'bench/results/mellum_hermes_normal_v61_studio_20261204_live']
proofs = {}
for folder in map(Path, paths):
    closeout = json.loads((folder / 'closeout.json').read_text())
    verification = json.loads((folder / 'verification.json').read_text())
    assert closeout['n'] == closeout['pass'] == closeout['manual_reviews'] == 72 and closeout['process_exit'] == 0
    assert verification['candidate_gate'] and verification['pass'] == 72
    for name in ['closeout.json', 'verification.json']:
        proofs[str(folder / name)] = sha(folder / name)
freeze = json.loads(Path('bench/results/mellum_studio_regression_freeze_v11_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Complete reviewed Studio development pair only;entry to original-workload qualification. This is exposed content,not independent or global RC qualification. Raw punctuation grades and explicit predeclared adjudications remain retained.',
          'pi': {'n': 72, 'pass': 72}, 'hermes': {'n': 72, 'pass': 72},
          'source_union_verified': len(freeze['source_union_sha256']), 'evidence_sha256': proofs,
          'candidate_gate': True, 'release_candidate_gate': False, 'producer_sha256': sha(__file__)}
with Path('bench/results/mellum_studio_paired_regression_v2_20261204.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
