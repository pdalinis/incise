"""Pin actual 0.10.0 archives for a fresh twenty-turn development screen.

This screen diagnoses the promoted package; it cannot replace the frozen
three-seed, full56 release qualification.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = json.loads(Path('/private/tmp/incise-010-candidate-r1/manifest.json').read_text())
    context = json.loads((ROOT / 'bench/sensenova_receipt_context_v1_20261201_addendum.json').read_text())
    selected = ['append-hotfix-note', 'delete-install-macos', 'promote-api',
                'notes-second-ordinal', 'append-after-fence', 'append-atx-line',
                'append-macos-note', 'add-row-aligned-short',
                'add-item-nested-asterisk', 'insert-release-at-top',
                'set-build-jobs', 'get-whole-table']
    # Pin evaluator dependencies conservatively, including independent oracles.
    sources = sorted({p for pattern in ['bench/*.py', 'bench/*.ts', 'bench/*.mjs',
                                      'bench/tasks/*.json', 'crates/*/src/*.rs']
                      for p in ROOT.glob(pattern) if p.is_file()})
    source_hashes = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    for host, seed in [('hermes', 541), ('pi', 547)]:
        p = json.loads((ROOT / f'bench/sensenova_{host}_literal_guard_v2_20261201_plan.json').read_text())
        reference = json.loads((ROOT / f'bench/sensenova_{host}_full56_v2_20261201_plan.json').read_text())
        by_id = {c['id']: c for c in reference['cases']}
        p['cases'] = reference['cases'][-4:] + [by_id['public--' + name] for name in selected]
        p.update({k: manifest[k] for k in ['release_version', 'binary', 'binary_sha256', 'cli_archive', 'cli_archive_sha256', 'source_commit']})
        p.update(manifest['hosts'][host])
        p.update(seed=seed, profile='auto', prototype_tools=False,
                 inspection_prototype=False, host_patch=False,
                 source_sha256=source_hashes, fixture_root=context['context_root'],
                 fixture_sha256=context['sha256'], documents=reference['documents'])
        p.pop('prototype_assets_sha256', None)
        p['objective'] = 'Actual packaged 0.10.0 twenty-turn development screen with ordinary tools and resumed authored pairs.'
        p['scope'] = 'Development only: unchanged authored8 followed by twelve frozen public tasks. All failures retained. Not full56 release qualification.'
        p['stopping_rule'] = 'Require complete native CPU pass first. Record real model output and prefix-bound factual review after every case. Stop on inaccurate outcome or failed workflow.'
        p['control'] = 'Exact extracted published-layout candidate archive; no private product or native host overlay.'
        p['cpu_reference'] = 'Fresh twenty-turn CPU pool for this archive and plan; scripted output is not model accuracy.'
        p['results'] = {stage: f'bench/results/sensenova_{host}_candidate010_screen20_v1_20261201_{stage}' for stage in ['cpu', 'live']}
        if host == 'hermes':
            p['configuration'] = str(Path(p['plugin_package']) / 'examples/sensenova-models.json')
            p.update(provider_controls=True, system_guidance=True, eager_tools=True)
        else:
            import sensenova_pi_candidate_v1 as controller
            p['pi_dependencies_sha256'] = controller.sdk_digest(ROOT / 'plugins/pi/node_modules')
            example = json.loads((Path(p['plugin_package']) / 'examples/sensenova-models.json').read_text())
            p['model_definition'] = example['providers']['sensenova-local']['models'][0]
            p['configuration'] = str(Path(p['plugin_package']) / 'examples/sensenova-models.json')
        destination = ROOT / f'bench/sensenova_{host}_candidate010_screen20_v1_20261201_plan.json'
        assert not destination.exists()
        destination.write_text(json.dumps(p, indent=2) + '\n')
        print(destination.name, sum(len(c['turns']) for c in p['cases']))


if __name__ == '__main__':
    main()
