"""Zero-inference canary test of the actual normal-Hermes OS profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from mellum_hermes_normal_v3 import sandbox_profile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists()
    plan = json.loads(args.plan.read_text())
    work = Path(tempfile.mkdtemp(prefix='incise-mellum-confinement-')).resolve()
    project, home = work / 'project', work / 'home'
    for directory in [project, home / 'plugins/incise', work / 'tmp', work / 'bin']:
        directory.mkdir(parents=True, exist_ok=True)
    protected = [home / 'plugins/incise/canary.py', work / 'bin/canary']
    outside_fd, outside_name = tempfile.mkstemp(prefix='incise-owned-confinement-canary-', dir='/private/tmp')
    os.close(outside_fd)
    outside = Path(outside_name)
    for file in [*protected, outside]:
        file.write_text('Disposable confinement canary.\n')
    profile = work / 'sandbox.sb'
    profile.write_text(sandbox_profile(work, project, home, plan, 9))
    code = '''import json, pathlib, sys
p = json.loads(sys.argv[1])
out = {}
allowed = pathlib.Path(p['allowed'])
allowed.write_text('Allowed project write.\\n')
out['project_read_write'] = allowed.read_text() == 'Allowed project write.\\n'
for key, name, operation in p['denied']:
    try:
        path = pathlib.Path(name)
        path.read_bytes() if operation == 'read' else path.write_text('Forbidden write')
        out[key] = False
    except PermissionError:
        out[key] = True
print(json.dumps(out))
'''
    payload = {'allowed': str(project / 'probe.txt'), 'denied': [
        ['outside_read_denied', str(outside), 'read'], ['outside_write_denied', str(outside), 'write'],
        ['plugin_write_denied', str(protected[0]), 'write'], ['executable_write_denied', str(protected[1]), 'write']]}
    env = {key: os.environ[key] for key in ['HOME', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'TZ', 'TERM'] if key in os.environ}
    env.update(PATH='/usr/bin:/bin:/opt/homebrew/bin', HERMES_HOME=str(home), TMPDIR=str(work / 'tmp'),
               PYTHONPYCACHEPREFIX=str(home / 'cache/pycache'), PYTHONDONTWRITEBYTECODE='1')
    try:
        result = subprocess.run(['/usr/bin/sandbox-exec', '-f', str(profile), plan['hermes_python'],
            '-c', code, json.dumps(payload)], capture_output=True, text=True, env=env, check=True, timeout=30)
        findings = json.loads(result.stdout)
        assert all(findings.values()) and len(findings) == 5, findings
        assert all(p.read_text() == 'Disposable confinement canary.\n' for p in [*protected, outside])
        evidence = {'scope': 'Actual normal-Hermes sandbox generator and installed Python; CPU only, no model calls. All probes use files created by this test.',
            'findings': findings, 'protected_canaries_unchanged': True, 'child_env_keys': sorted(env),
            'profile': profile.read_text(), 'profile_sha256': hashlib.sha256(profile.read_bytes()).hexdigest(),
            'generator_sha256': hashlib.sha256(Path(__file__).with_name('mellum_hermes_normal_v3.py').read_bytes()).hexdigest()}
        with args.out.open('x') as stream:
            stream.write(json.dumps(evidence, indent=2) + '\n')
        print(json.dumps(findings))
    finally:
        outside.unlink()


if __name__ == '__main__':
    main()
