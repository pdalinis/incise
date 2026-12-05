"""Archive the unpublished current-evidence setup/site delta without promotion."""
from pathlib import Path
import datetime
import hashlib
import json
import tarfile

root = Path.cwd()
draft = root / 'target/release-prep/mellum'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
previous = json.loads((draft / 'draft-manifest-v6.json').read_text())
names = list(previous['members_sha256'])
replacements = {'checks/check-site-v6.py': 'checks/check-site-v7.py',
    'site-validation-v6.json': 'site-validation-v7.json',
    'setup-checks-v7.json': 'setup-checks-v8-evidence.json'}
names = [replacements.get(name, name) for name in names]
names += ['setup-checks-v8-status.json', 'setup-checks-v8-local.json']
assert len(names) == len(set(names))
for name in names:
    assert (draft / name).is_file()
site_check = json.loads((draft / 'site-validation-v7.json').read_text())
assert site_check['html_pages'] == 13 and not site_check['new_internal_link_or_fragment_errors']
assert site_check['setup_incise_check'] == 'clean' and not site_check['release_candidate']
assert all(sha(root / name) == value for name, value in previous['baseline_site_sha256'].items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Unpublished development setup and existing-brand GitHub Pages delta. Current unchanged-source PiStudio72 reviewed passes,explicit2 approval-wording adjudications;Hermes focused2 only,full and independent model qualification pending. No publication or RC claim.',
    'baseline_origin_main': previous['baseline_origin_main'],
    'baseline_site_sha256': previous['baseline_site_sha256'],
    'members_sha256': {name: sha(draft / name) for name in names},
    'site_changed_paths': site_check['changed_draft_paths'],
    'current_execution_source_pins_verified': site_check['current_execution_source_pins_verified'],
    'metrics_population_separation': site_check['metrics_population_separation'],
    'visual_qa': site_check['visual_qa'], 'release_candidate': False,
    'remaining': 'Full current Hermes regression,original regressions and independent model qualification,final version/package/source bridge,CI,docs/site refresh and qualified-source publication.',
    'producer_sha256': sha(__file__)}
manifest = draft / 'draft-manifest-v7.json'
assert not manifest.exists()
manifest.write_text(json.dumps(report, indent=2) + '\n')
archive = root / 'bench/results/mellum_release_docs_draft_v7_20261204.tar.gz'
assert not archive.exists()
with tarfile.open(archive, 'w:gz') as tar:
    for name in names + ['draft-manifest-v7.json']:
        tar.add(draft / name, arcname=name, recursive=False)
with tarfile.open(archive) as tar:
    assert set(tar.getnames()) == set(names + ['draft-manifest-v7.json'])
    for name, digest in report['members_sha256'].items():
        assert hashlib.sha256(tar.extractfile(name).read()).hexdigest() == digest
report['archive_sha256'] = sha(archive)
report['archive_bytes'] = archive.stat().st_size
with (root / 'bench/results/mellum_release_docs_draft_v7_20261204.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'archive_bytes': report['archive_bytes'], 'members': len(names),
                  'html_pages_checked': 13, 'link_errors': 0, 'release_candidate': False}))
