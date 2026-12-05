"""Check source, CPU execution, runtime and existing confinement before model calls."""
from pathlib import Path
import datetime
import hashlib
import json
import shlex
import subprocess
import sys
import urllib.request

sys.path.insert(0, 'bench')
import mellum_hermes_normal_audit_v8 as auditor

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
planpath = Path('bench/mellum_hermes_normal_v75_checkbox_append_20261204_plan.json')
plan = read(planpath)
operator = Path(__file__).resolve().parent
destination = operator / 'live-admission.json'
assert not destination.exists() and not Path(plan['results']['live']).exists()
for field in ['source_sha256', 'fixture_sha256', 'host_sha256']:
    assert all(sha(p) == h for p, h in plan[field].items()), field
assert sha(plan['binary']) == plan['binary_sha256']
cpu = Path(plan['results']['cpu'])
summary = read(cpu / 'summary.json')
assert summary['recorded_turns'] == 2 and summary['stopped'] is None
assert summary['actual_provider_requests'] == 0
verified = auditor.audit(planpath.resolve(), 'cpu', None)
assert verified['n'] == verified['pass'] == 2 and verified['execution_gate']
assert not verified['candidate_gate']
with (cpu / 'verification.json').open('x') as stream:
    json.dump(verified, stream, indent=2)
    stream.write('\n')
confinement = read(plan['confinement_verification'])
assert confinement['generator_sha256'] == sha(plan['controller'])
assert len(confinement['findings']) == 5 and all(confinement['findings'].values())
assert confinement['protected_canaries_unchanged']
checkpoint = read('bench/results/mellum_checkpoint_before_full_v1_20261204.json')
st = Path(checkpoint['model_path']).stat()
assert (st.st_size, st.st_ino, st.st_mtime_ns, st.st_ctime_ns) == tuple(
    checkpoint[k] for k in ['model_bytes', 'model_inode', 'model_mtime_ns', 'model_ctime_ns'])
process = checkpoint['process']
assert subprocess.check_output(['ps', '-p', str(process['pid']), '-o', 'lstart='], text=True).strip() == process['started']
argv = shlex.split(subprocess.check_output(['ps', '-p', str(process['pid']), '-o', 'command='], text=True))
assert argv[0] == process['executable'] and sha(argv[0]) == process['executable_sha256']
assert all(argv[argv.index(k) + 1] == v for k, v in process['nonsecret_inference_flags'].items())
get = lambda path: json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1') + path, timeout=15))
assert get('/props') == plan['runtime'] and all(not slot['is_processing'] for slot in get('/slots'))
report = {
    'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Admission to focused exposed Hermes recovery2 only; not completed model or RC qualification.',
    'plan_sha256': sha(planpath), 'cpu_n': 2, 'cpu_pass': 2, 'cpu_process_exit': 0,
    'cpu_verification_sha256': sha(cpu / 'verification.json'),
    'source_and_host_inputs_verified': True, 'same_server_process_runtime_flags': True,
    'confinement_sha256': sha(plan['confinement_verification']),
    'model_idle_before_launch': True, 'actual_model_hosts_serial': True,
    'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'candidate_gate': False, 'producer_sha256': sha(__file__),
}
with destination.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
