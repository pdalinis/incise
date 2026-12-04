#!/usr/bin/env python3
"""Transparent observer retaining actual version-matched reader output and hashes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
binary = os.environ['MELLUM_REAL_INCISE']
trace = os.environ['MELLUM_CLI_TRACE']
stdin = sys.stdin.buffer.read() if '--args-file' in args and '-' in args else None
mutation = len(args) > 1 and args[0].startswith(('table-', 'list-', 'section-', 'frontmatter-'))
record = {'argv': args.copy()}
if mutation and Path(args[1]).is_file() and not {'--help', '-h'}.intersection(args):
    path = Path(args[1]).resolve()
    allowed = Path(os.environ['MELLUM_ALLOWED_FILE']).resolve()
    if path != allowed:
        raise SystemExit('Evaluation isolation: mutation outside task fixture')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    readers = []
    for name in ('tables', 'lists', 'outline', 'keys'):
        r = subprocess.run([binary, name, str(path), '--json'], capture_output=True, check=True)
        readers.append({'reader': name, 'report': json.loads(r.stdout)})
    record['inspection'] = {'hash': digest, 'readers': readers}
    if '--if-match' not in args:
        args += ['--if-match', digest]
result = subprocess.run([binary, *args], input=stdin, capture_output=True)
record['exit'] = result.returncode
if args and args[0] in {'tables', 'lists', 'outline', 'keys', 'rows', 'items'} and result.returncode == 0:
    try:
        record['reader_report'] = json.loads(result.stdout)
        record['binary_sha256'] = os.environ.get('MELLUM_BINARY_SHA256')
    except (ValueError, UnicodeError):
        record['reader_output_unparseable'] = True
if mutation and result.returncode == 0 and Path(args[1]).is_file() and not {'--help', '-h', '--dry-run'}.intersection(args):
    checked = subprocess.run([binary, 'check', args[1], '--json'], capture_output=True, check=True)
    record['check'] = json.loads(checked.stdout)
with open(trace, 'a') as f:
    f.write(json.dumps(record) + '\n')
sys.stdout.buffer.write(result.stdout)
sys.stderr.buffer.write(result.stderr)
sys.exit(result.returncode)
