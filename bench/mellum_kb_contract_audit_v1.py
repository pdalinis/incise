"""Supplement byte grades with actual structured dispatch and YAML scalar intent.

Requires development-only PyYAML. Original rows and grades are never changed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def value_at(metadata, address):
    current = metadata
    for token in re.findall(r"([^.[\]]+)|\[(\d+)\]", address):
        current = current[token[0]] if token[0] else current[int(token[1])]
    return current


def audit(plan_path):
    plan = json.loads(plan_path.read_text())
    assert all(sha(ROOT / path) == digest for path, digest in plan['source_sha256'].items()), 'Source drift'
    assert sha(plan['binary']) == plan['binary_sha256'], 'Binary drift'
    cases = {c['id']: c for c in json.loads((ROOT / plan['cases']).read_text())['cases']}
    rows = [json.loads(s) for s in (ROOT / plan['results_dir'] / 'raw.jsonl').read_text().splitlines()]
    expected = {(name, seed) for seed in plan['seeds'] for name in plan['tasks']}
    actual = [(r['task_id'], r['seed']) for r in rows]
    assert len(set(actual)) == len(actual) and set(actual) == expected, 'Incomplete run'
    records = []
    for row in rows:
        case = cases[row['task_id']]
        checks = []
        setters = [op for op in case['expected_operations'] if op['operation'] == 'frontmatter-set-typed']
        if setters:
            try:
                metadata = yaml.safe_load(row['final_document'].split('---\n', 2)[1])
            except (IndexError, yaml.YAMLError):
                metadata = None
            for op in setters:
                args = op['arguments']
                try:
                    observed = value_at(metadata, args['key'])
                    passed = type(observed) is type(args['value']) and observed == args['value']
                    observed_type = type(observed).__name__
                except (TypeError, KeyError, IndexError):
                    passed, observed_type = False, 'absent'
                checks.append({'key': args['key'], 'requested_type': type(args['value']).__name__,
                               'observed_type': observed_type, 'pass': passed})
        trace_path = ROOT / row['cli_trace']
        trace = [json.loads(s) for s in trace_path.read_text().splitlines()] if trace_path.exists() else []
        writes = [r for r in trace if r.get('exit') == 0 and r.get('argv')
                  and r['argv'][0].startswith(('table-', 'list-', 'section-', 'frontmatter-'))]
        changed = row['initial_sha256'] != row['final_sha256']
        generic = [r['name'] for r in row.get('tool_results', []) if not r.get('is_error')
                   and r.get('name') in {'edit', 'write', 'patch', 'write_file'}
                   and (r.get('details') or {}).get('changed') is True]
        # Every positive case in these KB sets declares structured operations;
        # none is a request for a prose-only substitution inside a paragraph.
        structured = not changed or (not generic and any(
            r.get('check', {}).get('hash') == row['final_sha256'] for r in writes))
        records.append({'task_id': row['task_id'], 'seed': row['seed'], 'changed': changed,
                        'scalar_checks': checks, 'scalar_intent_pass': all(c['pass'] for c in checks),
                        'structured_dispatch_pass': structured, 'generic_changed_tools': generic,
                        'successful_cli_operations': [r['argv'][0] for r in writes]})
    return {'scope': 'Supplemental contract audit, separate from retained byte/workflow/factuality grades. '
                    'This does not establish model accuracy, complete ordinary-tool confinement or final-reply factuality.',
            'plan': str(plan_path.relative_to(ROOT)), 'auditor_sha256': sha(__file__),
            'pyyaml_version': yaml.__version__, 'n': len(records),
            'scalar_intent_pass': sum(r['scalar_intent_pass'] for r in records),
            'structured_dispatch_pass': sum(r['structured_dispatch_pass'] for r in records),
            'contract_gate': all(r['scalar_intent_pass'] and r['structured_dispatch_pass'] for r in records),
            'cases': records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    report = audit(args.plan.resolve())
    with args.out.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
