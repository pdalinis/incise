"""Independent YAML decoding plus byte-oracle validation of opt-in typed scalars.

Run with a development Python that has PyYAML; it is not a core dependency.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import yaml
from incise_ops import apply_op

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', type=Path, default=ROOT / 'target/debug/incise')
    parser.add_argument('--legacy-binary', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert not args.out.exists()
    values = ['true', 'false', 'null', '~', '7', '1.5', '1e3', '2026-09-12', 'yes', 'on', '',
              '0.5.0', ' café 🐦 ', 'a\nb\tc\r\x00\x7f\x85\u2028\u2029', '\\"quoted',
              True, False, None, -3, 0, 7, 1.0, 1.5]
    before = (ROOT / 'corpus/frontmatter/rich.md').read_text()
    records = []
    with tempfile.TemporaryDirectory(prefix='incise-typed-semantics-') as directory:
        file = Path(directory) / 'note.md'
        for value in values:
            shutil.copyfile(ROOT / 'corpus/frontmatter/rich.md', file)
            operation = {'key': 'draft', 'value': value, 'must_exist': True}
            oracle, error = apply_op(before, 'frontmatter-set-typed', operation)
            assert error is None, error
            result = subprocess.run([str(args.binary), 'frontmatter-set-typed', str(file), '--args',
                json.dumps(operation), '--if-match', hashlib.sha256(before.encode()).hexdigest(), '--json'],
                capture_output=True, text=True, check=True)
            actual = file.read_text()
            assert actual == oracle
            metadata = actual.split('---\n', 2)[1]
            decoded = yaml.safe_load(metadata)['draft']
            assert type(decoded) is type(value) and decoded == value, (repr(value), repr(decoded))
            check = json.loads(subprocess.check_output([str(args.binary), 'check', str(file), '--json']))
            assert check['hash'] == hashlib.sha256(actual.encode()).hexdigest()
            records.append({'value': value, 'python_type': type(value).__name__, 'yaml_type': type(decoded).__name__,
                            'result': json.loads(result.stdout), 'check': check})
        legacy_refusal = None
        if args.legacy_binary:
            shutil.copyfile(ROOT / 'corpus/frontmatter/rich.md', file)
            old = subprocess.run([str(args.legacy_binary), 'frontmatter-set-typed', str(file), '--args',
                '{"key":"draft","value":"true"}', '--json'], capture_output=True, text=True)
            assert old.returncode != 0 and file.read_text() == before
            legacy_refusal = {'exit_code': old.returncode, 'document_unchanged': True}
    report = {'scope': 'CPU only. Exact independent Python byte oracle plus PyYAML semantic type/value checks; no model inference.',
              'pyyaml_version': yaml.__version__, 'cases': records, 'n': len(records), 'pass': len(records),
              'binary_sha256': hashlib.sha256(args.binary.read_bytes()).hexdigest(),
              'old_binary_refuses_without_mutation': legacy_refusal}
    with args.out.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'n': report['n'], 'pass': report['pass'], 'old_binary_refusal': legacy_refusal}))


if __name__ == '__main__':
    main()
