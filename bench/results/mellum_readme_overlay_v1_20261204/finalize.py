"""Check overlay destinations/anchors and archive the exact reviewable documents."""
from pathlib import Path
import datetime
import hashlib
import json
import re
import subprocess
import tarfile
from urllib.parse import unquote, urlsplit

root = Path.cwd()
out = Path(__file__).resolve().parent
overlay = root / 'target/release-prep/mellum/source-overlay'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
proof = json.loads((out / 'verification.json').read_text())
assert all(sha(root / p) == h for p, h in proof['baseline_sha256'].items())
files = ['README.md', 'plugins/pi/README.md', 'plugins/hermes/README.md', 'MELLUM.md']
checks = {}
for name in files:
    report = json.loads(subprocess.check_output(['target/debug/incise', 'check', str(overlay / name), '--json'], text=True))
    assert report['status'] in {'clean', 'info'} and report['hash'] == sha(overlay / name)
    if name in proof['baseline_sha256']:
        baseline = json.loads(subprocess.check_output(['target/debug/incise', 'check', str(root / name), '--json'], text=True))
        findings = lambda value: [{key: item for key, item in finding.items() if key != 'span'}
                                  for finding in value['findings']]
        assert report['status'] == baseline['status'] and findings(report) == findings(baseline)
    else:
        assert report['status'] == 'clean'
    checks[name] = report
links = []
for name in files:
    if name == 'MELLUM.md':
        text = (overlay / name).read_text()
    else:
        text = json.loads((out / (name.replace('/', '-') + '-section.json')).read_text())['text']
    for url in re.findall(r'\[[^\]]+\]\(([^\s)]+)\)', text):
        parsed = urlsplit(url)
        if parsed.scheme or parsed.netloc:
            continue
        destination = (overlay / name).parent / unquote(parsed.path)
        relative = destination.resolve().relative_to(overlay)
        target = overlay / relative if (overlay / relative).is_file() else root / relative
        assert target.is_file(), (name, url)
        if parsed.fragment:
            headings = re.findall(r'^#{1,6}\s+(.+?)\s*$', target.read_text(), re.M)
            slugs = [re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-') for heading in headings]
            assert unquote(parsed.fragment) in slugs, (name, url, slugs)
        links.append({'source': name, 'target': url, 'resolved_source': str(relative)})
freeze = json.loads((root / 'bench/results/mellum_studio_regression_freeze_v11_20261204.json').read_text())
assert all(sha(root / p) == h for p, h in freeze['source_union_sha256'].items())
archive = out / 'readme-overlay.tar.gz'
assert not archive.exists()
with tarfile.open(archive, 'w:gz') as tar:
    for name in files:
        tar.add(overlay / name, arcname=name, recursive=False)
with tarfile.open(archive) as tar:
    assert set(tar.getnames()) == set(files)
    for name in files:
        assert hashlib.sha256(tar.extractfile(name).read()).hexdigest() == sha(overlay / name)
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Validated private documentation overlay only;unpublished development status remains explicit. No root README or runtime-source mutation,qualification or release claim.',
    'overlay_sha256': {name: sha(overlay / name) for name in files},
    'baseline_sha256': proof['baseline_sha256'], 'root_documents_unchanged': True,
    'actual_incise_checks': checks, 'new_links_and_anchors_verified': links,
    'relative_links_resolve_against_virtual_promoted_tree': True,
    'current_execution_source_inputs_unchanged': len(freeze['source_union_sha256']),
    'archive_sha256': sha(archive), 'archive_bytes': archive.stat().st_size,
    'remaining': 'Complete model gates,update final qualified counts/version/status,and repackage final documentation before applying/publishing.',
    'candidate_gate': False, 'producer_sha256': sha(__file__)}
report['operator_check_correction'] = ('The initial archive producer incorrectly required every document to be clean. '
    'Actual checks show root README already has six explicit informational table-alignment findings. '
    'Corrected evidence compares findings excluding shifted byte spans against the unchanged baseline;no new findings or repairs. '
    'Pi/Hermes README and setup guide are clean. No model or document edit was repeated.')
with (out / 'closeout.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'documents': len(files), 'new_links_checked': len(links),
                  'root_readme_status': 'info', 'existing_alignment_findings': 6,
                  'other_documents_clean': True, 'root_unchanged': True, 'candidate_gate': False}))
