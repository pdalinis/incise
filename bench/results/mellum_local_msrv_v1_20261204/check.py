"""Validate Rust1.85.0 in an isolated target without replacing measured B1."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import subprocess
import time

root = Path.cwd()
out = Path(__file__).resolve().parent
target = Path('/private/tmp/incise-mellum-msrv-target-v1')
assert not target.exists()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
prior = json.loads((root / 'bench/results/mellum_paired_package_preflight_v13_20261204/preparation.json').read_text())
sources = {p: h for p, h in prior['source_sha256'].items()
           if p.startswith('crates/') or p in ['Cargo.toml', 'Cargo.lock']}
assert len(sources) == 37 and all(sha(root / p) == h for p, h in sources.items())
binary = root / 'target/debug/incise'
binary_hash = sha(binary)
env = {**os.environ, 'RUSTUP_TOOLCHAIN': '1.85.0', 'CARGO_TERM_COLOR': 'never'}
tools = {name: subprocess.check_output([name, '--version'], env=env, text=True).strip()
         for name in ['cargo', 'rustc']}
assert tools['rustc'].startswith('rustc 1.85.0 ')
commands = [['cargo', 'test', '--workspace', '--locked', '--offline', '--target-dir', str(target)],
            ['cargo', 'build', '--workspace', '--release', '--locked', '--offline', '--target-dir', str(target)]]
plan = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Local native AppleSilicon MSRV1.85.0 tests and release build only;not remote cross-platformCI or model qualification.',
    'source_sha256': sources, 'measured_binary_sha256': binary_hash,
    'isolated_target': str(target), 'toolchains': tools, 'commands': commands}
with (out / 'plan.json').open('x') as stream:
    json.dump(plan, stream, indent=2)
    stream.write('\n')
checks = []
for number, command in enumerate(commands, 1):
    started = time.monotonic()
    log = out / f'{number:02}.log'
    with log.open('x') as stream:
        result = subprocess.run(command, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT)
    checks.append({'argv': command, 'exit_code': result.returncode,
        'elapsed_s': round(time.monotonic() - started, 3), 'log_sha256': sha(log)})
    print(json.dumps(checks[-1]), flush=True)
    if result.returncode:
        break
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': plan['scope'], 'toolchains': tools, 'checks': checks,
    'all_required_pass': len(checks) == 2 and all(check['exit_code'] == 0 for check in checks),
    'source_inputs_unchanged': all(sha(root / p) == h for p, h in sources.items()),
    'measured_B1_unchanged': sha(binary) == binary_hash,
    'plan_sha256': sha(out / 'plan.json'), 'producer_sha256': sha(__file__),
    'actual_model_calls': 0, 'candidate_gate': False}
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report), flush=True)
assert report['all_required_pass'] and report['source_inputs_unchanged'] and report['measured_B1_unchanged']
