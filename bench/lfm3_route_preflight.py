#!/usr/bin/env python3
"""Audit route reach and executor outcomes on copies, with no model inference."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

import lfm3_diagnostic as diagnostic

ROOT = diagnostic.ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    tasks = diagnostic.original.composition.load_tasks()
    populations = {}
    for mode in ('safe-routed-framed', 'safe-routed-canonical', 'lfm3-routed'):
        with tempfile.TemporaryDirectory(prefix='incise-lfm3-route-') as directory:
            work = Path(directory)
            config = {'tasks': [{**t, 'prompt': (f"In @{t['fixture']}, {t['instruction']}"
                       if mode == 'safe-routed-canonical' else diagnostic.original.prompt_for(t))} for t in tasks],
                'root': str(ROOT), 'work': str(work), 'mode': mode,
                'binary': str(Path.home() / '.local/bin/incise'),
                'standard': list(diagnostic.original.INCISE_TOOLS)}
            path = work / 'config.json'
            path.write_text(json.dumps(config))
            subprocess.run(['node', '--experimental-strip-types', str(ROOT / 'bench/lfm3_route_preflight.mjs'), str(path)], check=True)
            rows = json.loads((work / 'audit.json').read_text())
            for row, task in zip(rows, tasks, strict=True):
                if row.get('result') and diagnostic.original.composition.task_family(task) != 'table-read':
                    row['strict_executor_grade'] = diagnostic.original.outcome_row(task,
                        {'tool_calls': [], 'tool_results': []}, row['before'], row['final_document'])
            populations[mode] = {'rows': rows, 'tasks': len(rows),
                'routed': sum(r['route'] != 'standard' for r in rows),
                'execution_errors': sum(bool(r.get('error')) for r in rows),
                'editing_outcomes': dict(Counter(r['strict_executor_grade']['outcome'] for r in rows if 'strict_executor_grade' in r)),
                'diagnostic_editing_outcomes': {r['task_id']: r.get('strict_executor_grade') for r in rows
                                               if r['task_id'] in diagnostic.TASK_IDS}}
    paths = [ROOT / 'bench/lfm3_route_preflight.py', ROOT / 'bench/lfm3_route_preflight.mjs']
    paths += sorted((ROOT / 'plugins/pi/extension').glob('*.ts'))
    paths += [ROOT / t['fixture'] for t in tasks]
    evidence = {'scope': 'Deterministic route resolution and direct executor application on copies. No model inference or accuracy claim.',
        'populations': populations, 'created_at': diagnostic.original.utcnow(),
        'source_hashes': {str(p.relative_to(ROOT)): diagnostic.original.composition.sha256_file(p) for p in set(paths)},
        'binary_sha256': diagnostic.original.composition.sha256_file(Path.home() / '.local/bin/incise')}
    with args.out.open('x') as handle:
        json.dump(evidence, handle, indent=2)
        handle.write('\n')
    print(json.dumps({mode: {k: v for k, v in value.items() if k not in ('rows', 'diagnostic_editing_outcomes')}
                      for mode, value in populations.items()}, indent=2))


if __name__ == '__main__':
    main()
