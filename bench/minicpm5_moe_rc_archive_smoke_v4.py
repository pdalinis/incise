#!/usr/bin/env python3
"""Load extracted RC archives through actual hosts; CPU provider, no global install."""
import argparse, hashlib, importlib.util, json, shutil, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'bench'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def main(artifacts, evidence):
    evidence.mkdir()
    stage = Path(tempfile.mkdtemp(prefix='incise-minicpm5-moe-archive-')).resolve()
    (stage/'plugins').mkdir(); (stage/'bench/results').mkdir(parents=True)
    with tarfile.open(artifacts/'pi-incise-0.10.0-rc.1.tgz') as archive:
        archive.extractall(stage, filter='data')
    (stage/'package').rename(stage/'plugins/pi')
    with tarfile.open(artifacts/'incise-hermes-v0.10.0-rc.1.tar.gz') as archive:
        archive.extractall(stage/'plugins', filter='data')
    (stage/'plugins/incise').rename(stage/'plugins/hermes')
    (stage/'plugins/pi/node_modules').symlink_to((ROOT/'plugins/pi/node_modules').resolve())
    for kind in ['debug', 'release']:
        (stage/'target'/kind).mkdir(parents=True)
        (stage/'target'/kind/'incise').symlink_to(ROOT/'target/release/incise')
    for name in ['minicpm5_moe_pi_trial_v1.mjs', 'minicpm5_moe_pi_session_v1.mjs', 'mellum_checking_cli_v2.py']:
        shutil.copy2(ROOT/'bench'/name, stage/'bench'/name)
    summaries = []
    for filename, chosen in [('minicpm5_moe_rc_full_v1', ['insert-release-at-top', 'insert-nested-ratelimits', 'set-build-target', 'set-draft-true', 'get-escaped-cell', 'get-filter-no-match', 'get-ordinal-table']), ('minicpm5_moe_rc_fresh_v1', ['fresh-section-delete-leaf', 'fresh-mixed-code-command', 'fresh-compound-note-task']), ('minicpm5_moe_rc_session_v2', ['approval-read-reset'])]:
        host = load(filename); all_tasks = host.tasks(); selected = {name: all_tasks[name] for name in chosen}
        for task in selected.values():
            fixture = stage/task['fixture']; fixture.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/task['fixture'], fixture)
        host.ROOT = stage; host.tasks = lambda: selected
        plan_path = stage/'bench'/f'{filename}_archive_plan.json'; host.prepare(plan_path); host.run(plan_path, 'cpu', 'both')
        pool = stage/'bench/results'/f'{plan_path.stem.removesuffix("_plan")}_cpu_both'
        destination = evidence/filename; shutil.copytree(pool, destination)
        rows = [json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
        assert len(rows) == 2*len(chosen) and all(row['exact_document'] and not row['source_pin_findings'] for row in rows)
        summaries.append({'cohort': filename, 'workflows': len(rows), 'all_exact': True})
    summary = {'scope': 'Actual Pi SDK and Hermes CLI loaded from extracted RC archives, CPU provider. No inference or global installation.', 'artifacts': json.loads((artifacts/'manifest.json').read_text()), 'checks': summaries}
    (evidence/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('artifacts', type=Path); parser.add_argument('evidence', type=Path)
    args = parser.parse_args(); main(args.artifacts, args.evidence)
