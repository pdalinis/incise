"""Read-only preflight and one-time admission before independent4 model exposure."""
from pathlib import Path
import datetime
import hashlib
import json
import shlex
import subprocess
import urllib.request

ROOT = Path.cwd()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
get = lambda route: json.load(urllib.request.urlopen('http://127.0.0.1:8081' + route, timeout=15))
planpath = Path('bench/mellum_pi_kb_independent4_v21_20261204_plan.json')
plan = read(planpath)
pool = Path(plan['results_dir'])
assert not (pool / 'raw.jsonl').exists()
assert not (pool / 'live-entry.json').exists()
assert not Path('bench/results/mellum_hermes_normal_independent4_v35_20261204_live/raw.jsonl').exists()
assert get('/props') == plan['runtime']
assert all(not slot['is_processing'] for slot in get('/slots'))
freeze_path = Path('bench/results/mellum_independent4_construction_v1_20261204/qualification-freeze.json')
freeze = read(freeze_path)
assert len(freeze['source_union_sha256']) == 195
assert all(sha(ROOT / p) == h for p, h in freeze['source_union_sha256'].items())
assert all(sha(ROOT / p) == h for p, h in plan['source_sha256'].items())
assert sha(plan['binary']) == plan['binary_sha256']
gatepath = Path(plan['entry_verification'])
gate = read(gatepath)
assert gate['candidate_gate'] and gate['pi']['n'] == gate['pi']['pass'] == 56
assert gate['hermes']['n'] == gate['hermes']['pass'] == 72
assert all(sha(p) == h for p, h in gate['evidence_sha256'].items())
cpu_path = pool / 'cpu-dispatch-verification.json'
cpu = read(cpu_path)
assert cpu['n'] == cpu['mechanical_pass'] == 72 and cpu['actual_model_calls'] == 0
assert cpu['plan_sha256'] == sha(planpath) and cpu['source_pins_match']
hclose = read('bench/results/mellum_hermes_normal_v32_full_20261204_live/closeout.json')
assert hclose['process_exit'] == 0 and hclose['component_candidate_gate']
checkpoint_path = Path('bench/results/mellum_checkpoint_before_full_v1_20261204.json')
checkpoint = read(checkpoint_path)
st = Path(checkpoint['model_path']).stat()
assert (st.st_size, st.st_ino, st.st_mtime_ns, st.st_ctime_ns) == tuple(checkpoint[k] for k in ['model_bytes', 'model_inode', 'model_mtime_ns', 'model_ctime_ns'])
process = checkpoint['process']
pid = str(process['pid'])
started = subprocess.check_output(['ps', '-p', pid, '-o', 'lstart='], text=True).strip()
assert started == process['started']
argv = shlex.split(subprocess.check_output(['ps', '-p', pid, '-o', 'command='], text=True))
assert argv[0] == process['executable'] and sha(argv[0]) == process['executable_sha256']
for flag, value in process['nonsecret_inference_flags'].items():
    assert argv[argv.index(flag) + 1] == value
recipe = Path('bench/results/mellum_final_model_qualification_recipe_v1_20261204/qualify.py')
assert recipe.is_file()
assert get('/props') == plan['runtime']
slots = get('/slots')
assert slots and all(not slot['is_processing'] for slot in slots)
assert all(sha(ROOT / p) == h for p, h in freeze['source_union_sha256'].items())
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Admission to fresh independent4 Pi72 actual workflows only. Corpus model-unexposed before this cohort; developer-authored and CPU-exposed. Not a completed model or release qualification.',
    'plan': str(planpath), 'plan_sha256': sha(planpath),
    'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'source_pins_checked': len(plan['source_sha256']), 'all_source_pins_match': True,
    'joint_execution_freeze': str(freeze_path), 'joint_execution_freeze_sha256': sha(freeze_path),
    'frozen_union_files_checked': 195, 'binary_sha256': sha(plan['binary']),
    'entry_gate': str(gatepath), 'entry_gate_sha256': sha(gatepath),
    'cpu_proof_sha256': sha(cpu_path),
    'cpu_scope': '72 ideal dispatch calls only; not model or normal-hook qualification.',
    'checkpoint': str(checkpoint_path), 'checkpoint_sha256': sha(checkpoint_path),
    'gguf_stat_matches_fingerprinted_file': True, 'runtime_props_match': True,
    'same_server_process_and_executable': True, 'nonsecret_inference_flags_match': True,
    'model_idle_before_launch': True, 'actual_model_hosts_serial': True,
    'final_qualification_recipe_sha256': sha(recipe),
    'scheduling': 'Actual model hosts run serially on one GPU. CPU/I/O/operator work may overlap; all timing is descriptive, not controlled speed comparison. No product/schema/executor tuning between hosts or seeds.',
    'operator_helper': 'bench/results/mellum_pi_operator_review_v1_20261204/review.py',
    'operator_helper_sha256': sha('bench/results/mellum_pi_operator_review_v1_20261204/review.py'),
    'producer_sha256': sha(__file__), 'candidate_gate': False,
}
with (pool / 'live-entry.json').open('x') as output:
    json.dump(report, output, indent=2)
    output.write('\n')
print(json.dumps(report, indent=2))
