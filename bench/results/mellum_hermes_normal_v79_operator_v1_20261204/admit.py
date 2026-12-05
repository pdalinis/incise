"""One-time actual-host admission for the committed two-case repair protocols."""
from pathlib import Path
import datetime
import hashlib
import json
import shlex
import subprocess
import sys
import urllib.request

host = sys.argv[1]
assert host == 'hermes'
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
get = lambda p: json.load(urllib.request.urlopen('http://127.0.0.1:8081' + p, timeout=15))
pi_path = Path('bench/mellum_pi_kb_regression_v40_studio_20261204_plan.json')
pi = read(pi_path)
planpath = pi_path if host == 'pi' else Path('bench/mellum_hermes_normal_independent7_v79_20261204_plan.json')
plan = read(planpath)
pool = Path(plan['results_dir'] if host == 'pi' else plan['results']['live'])
assert not (pool / 'raw.jsonl').exists()
out = pool / 'live-entry.json' if host == 'pi' else Path('bench/results/mellum_hermes_normal_v79_operator_v1_20261204/live-admission.json')
assert not out.exists()
freeze_path = Path('bench/results/mellum_independent7_qualification_freeze_v1_20261204.json')
freeze = read(freeze_path)
assert freeze['plans_sha256'][str(planpath)] == sha(planpath)
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
for key in ['source_sha256', 'host_sha256', 'fixture_sha256']:
    assert all(sha(p) == h for p, h in plan.get(key, {}).items())
assert sha(plan['binary']) == plan['binary_sha256'] == freeze['binary_sha256']
cpu_path = Path(pi['results_dir']) / 'cpu-dispatch-verification.json' if host == 'pi' else Path(plan['results']['cpu']) / 'verification.json'
cpu = read(cpu_path)
assert cpu['n'] == 72
assert cpu['mechanical_pass'] == 72 and cpu['actual_model_calls'] == 0 if host == 'pi' else cpu['pass'] == 72 and cpu['execution_gate']
if host == 'pi':
    assert cpu['plan_sha256'] == sha(planpath)
else:
    prior = Path(pi['results_dir']) / 'closeout.json'
    assert read(prior)['process_exit'] == 0 and read(prior)['n'] == read(prior)['pass'] == 72
    assert read(Path(pi['results_dir']) / 'verification.json')['candidate_gate']
assert all(read(p)['candidate_gate'] for p in plan['entry_verifications'])
bridge_path=Path(plan['retained_pi_bridge']); bridge=read(bridge_path)
assert bridge['historical_plans_byte_identical'] and bridge['actual_reader_requests_compared']==128 and bridge['binding_hash_address_selector_value_noop_results_equal']
assert [v['pass'] for v in bridge['old_source_audits']]==[72,56]
for v in bridge['old_source_audits']:
 assert (Path(bridge['private_version_matched_root'])/v['plan']).read_bytes()==Path(v['plan']).read_bytes()
checkpoint_path = Path('bench/results/mellum_checkpoint_before_full_v1_20261204.json')
checkpoint = read(checkpoint_path)
st = Path(checkpoint['model_path']).stat()
assert (st.st_size, st.st_ino, st.st_mtime_ns, st.st_ctime_ns) == tuple(checkpoint[k] for k in ['model_bytes', 'model_inode', 'model_mtime_ns', 'model_ctime_ns'])
process = checkpoint['process']
assert subprocess.check_output(['ps', '-p', str(process['pid']), '-o', 'lstart='], text=True).strip() == process['started']
argv = shlex.split(subprocess.check_output(['ps', '-p', str(process['pid']), '-o', 'command='], text=True))
assert argv[0] == process['executable'] and sha(argv[0]) == process['executable_sha256']
assert all(argv[argv.index(k) + 1] == v for k, v in process['nonsecret_inference_flags'].items())
assert get('/props') == pi['runtime']
assert all(not slot['is_processing'] for slot in get('/slots'))
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Admission to exposed full Studio72 ' + host + ' repair test only. Not completed/full/fresh/RC qualification.',
    'plan': str(planpath), 'plan_sha256': sha(planpath),
    'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'freeze_sha256': sha(freeze_path), 'source_union_verified': len(freeze['source_union_sha256']),
    'binary_sha256': sha(plan['binary']), 'cpu_verification_sha256': sha(cpu_path),
    'checkpoint_sha256': sha(checkpoint_path), 'gguf_stat_matches_fingerprinted_file': True,
    'same_server_process_executable_flags': True, 'runtime_props_match': True,
    'model_idle_before_launch': True, 'actual_model_hosts_serial': True,
    'scheduling': 'One actual host at a time. CPU/I/O/operator work may overlap; timings descriptive. No product tuning between hosts or seeds.',
    'producer_sha256': sha(__file__), 'candidate_gate': False,
}
if host == 'hermes':
    report['pi_full_closeout_sha256'] = sha(prior)
    report['retained_pi_bridge_sha256'] = sha(bridge_path)
    report['retained_pi_actual_calls'] = 128
    report['confinement_verification_sha256'] = sha(plan['confinement_verification'])
if host == 'pi':
    pool.mkdir(exist_ok=True)
with out.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report, indent=2))
