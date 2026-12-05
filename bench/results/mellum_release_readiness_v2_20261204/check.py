"""Read public registry/repository readiness without reserving or publishing."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import json
import subprocess
import urllib.request

root = Path.cwd()
out = Path(__file__).resolve().parent
version = '0.10.0-preview.2'
packages = [json.loads((root / 'plugins/pi/package.json').read_text())['name']]
packages += [json.loads(p.read_text())['name'] for p in sorted((root / 'plugins/pi/native').glob('*/package.json'))]
assert len(packages) == 5
cache = '/private/tmp/incise-npm-release-read-cache'
def npm(name):
    result = subprocess.run(['npm', 'view', name, 'versions', '--json', '--cache', cache],
        capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, (name, result.stderr)
    versions = json.loads(result.stdout)
    versions = versions if isinstance(versions, list) else [versions]
    return {'name': name, 'public_package_read': True, 'current_preview1_present': '0.10.0-preview.1' in versions,
            'prospective_version_present': version in versions, 'published_versions': versions}
with ThreadPoolExecutor(max_workers=5) as executor:
    npm_packages = list(executor.map(npm, packages))
crates = []
for name in ['incise-core', 'incise-cli']:
    request = urllib.request.Request('https://crates.io/api/v1/crates/' + name,
        headers={'User-Agent': 'Incise-release-readiness (https://github.com/pdalinis/incise)'})
    data = json.load(urllib.request.urlopen(request, timeout=30))
    versions = [entry['num'] for entry in data['versions']]
    crates.append({'name': name, 'public_crate_read': True,
                   'prospective_version_present': version in versions, 'published_versions': versions})
tag = subprocess.run(['git', 'ls-remote', '--tags', 'origin', 'refs/tags/v' + version],
    capture_output=True, text=True, check=True, timeout=30)
releases = json.loads(subprocess.check_output(['gh', 'release', 'list', '--repo', 'pdalinis/incise',
    '--limit', '20', '--json', 'tagName,isPrerelease,isLatest'], text=True))
issue = json.loads(subprocess.check_output(['gh', 'issue', 'view', '78', '--repo', 'pdalinis/incise',
    '--json', 'number,state,title,body,url,updatedAt'], text=True))
assert issue['state'] == 'OPEN' and 'zero incorrect changed documents' in issue['body']
ahead, behind = map(int, subprocess.check_output(['git', 'rev-list', '--left-right', '--count', 'HEAD...origin/main'], text=True).split())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Read-only readiness snapshot only;does not reserve a version,prove qualification or authorize a premature push. Recheck all registries/tags immediately before final version promotion.',
    'prospective_version': version, 'npm': npm_packages, 'crates': crates,
    'prospective_remote_tag_present': bool(tag.stdout.strip()),
    'prospective_github_release_present': any(release['tagName'] == 'v' + version for release in releases),
    'recent_github_releases': releases,
    'remote_main': subprocess.check_output(['git', 'rev-parse', 'origin/main'], text=True).strip(),
    'local_ahead': ahead, 'local_behind': behind, 'remote_fetch_performed_before_snapshot': True,
    'issue': issue, 'version_reserved': False, 'published': False,
    'rust_msrv_proof': 'bench/results/mellum_local_msrv_v1_20261204/verification.json',
    'rust_msrv_proof_sha256': sha('bench/results/mellum_local_msrv_v1_20261204/verification.json'),
    'candidate_gate': False, 'producer_sha256': sha(__file__)}
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'npm_packages_read': 5, 'crates_read': 2,
    'prospective_version_found': any(p['prospective_version_present'] for p in npm_packages + crates),
    'prospective_tag_found': report['prospective_remote_tag_present'],
    'prospective_release_found': report['prospective_github_release_present'],
    'behind_remote_main': behind, 'version_reserved': False, 'candidate_gate': False}))
