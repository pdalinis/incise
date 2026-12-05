"""Admit full regression only after the complete focused67 cohort passes."""
from pathlib import Path
import datetime
import hashlib
import json

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
folder = Path('bench/results/mellum_hermes_normal_v67_nested_task_20261204_live')
closeout = read(folder / 'closeout.json')
assert closeout['n'] == closeout['pass'] == closeout['manual_reviews'] == 2
assert closeout['process_exit'] == 0 and read(folder / 'verification.json')['candidate_gate']
proof = read('bench/results/mellum_nested_task_preservation_v1_20261204/verification.json')
assert all(sha(p) == h for p, h in proof['source_sha256'].items())
pi = proof['pi_bridge']
assert pi['source_inputs_verified'] == 138 and all(sha(p) == h for p, h in pi['source_sha256'].items())
assert sha('target/debug/incise') == proof['binary_sha256']
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Exposed focused Hermes67 nested-task recovery2 plus exact unchanged Pi40 source bridge. Entry to fullHermes68 only,not full,fresh or RC.',
    'hermes': {'n': 2, 'pass': 2}, 'pi_studio_retained': {'n': 72, 'pass': 72, 'unchanged_source_inputs': 138},
    'evidence_sha256': {str(p): sha(p) for p in [folder / 'closeout.json', folder / 'verification.json',
        Path('bench/results/mellum_nested_task_preservation_v1_20261204/verification.json')]},
    'candidate_gate': True, 'release_candidate_gate': False, 'producer_sha256': sha(__file__)}
with Path('bench/results/mellum_nested_task_focused_entry_v1_20261204.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
