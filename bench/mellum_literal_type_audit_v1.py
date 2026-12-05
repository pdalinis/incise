"""Supplement a historical byte audit with explicitly requested string semantics."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import yaml


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--verification', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists()
    tasks = {c['id']: c for c in json.loads(args.cases.read_text())['cases']}
    original = json.loads(args.verification.read_text())
    indexed = {(c['task_id'], c['seed']): c for c in original['cases']}
    checks = []
    for line in args.run.read_text().splitlines():
        row = json.loads(line)
        instruction = tasks[row['task_id']]['instruction']
        match = re.fullmatch(r'Set ([A-Za-z_][A-Za-z0-9_]*) to the literal string ("(?:[^"\\]|\\.)*"), not a boolean\.', instruction)
        if not match:
            continue
        key, wanted = match[1], json.loads(match[2])
        document = row['final_document']
        assert hashlib.sha256(document.encode()).hexdigest() == row['final_sha256']
        assert document.startswith('---\n')
        metadata = yaml.safe_load(document.split('---\n', 2)[1])
        actual = metadata.get(key)
        passing = type(actual) is str and actual == wanted
        checks.append({'task_id': row['task_id'], 'seed': row['seed'], 'key': key, 'wanted': wanted,
                       'actual': actual, 'actual_yaml_type': type(actual).__name__, 'semantic_pass': passing,
                       'original_byte_workflow_pass': indexed[(row['task_id'], row['seed'])]['pass']})
    additional = sum(c['original_byte_workflow_pass'] and not c['semantic_pass'] for c in checks)
    report = {'scope': 'Supplemental semantic correction only. Historical byte/oracle audit and raw results remain unchanged. Other tasks are not newly semantically certified by this check.',
        'source_sha256': {str(p): sha(p) for p in [args.run, args.cases, args.verification, Path(__file__)]},
        'pyyaml_version': yaml.__version__, 'literal_string_checks': checks,
        'original_pass': original['pass'], 'additional_semantic_failures': additional,
        'corrected_pass_upper_bound': original['pass'] - additional,
        'release_gate': False,
        'claim_update': 'Byte agreement remains historical evidence. Explicit literal-string success claims contradicted by decoded YAML types are superseded.'}
    with args.out.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k not in {'source_sha256', 'literal_string_checks'}}, indent=2))


if __name__ == '__main__':
    main()
