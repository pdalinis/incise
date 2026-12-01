#!/usr/bin/env python3
"""Evaluation-only CLI observer with canonical current-fixture isolation."""
import json
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
binary = os.environ['SENSENOVA_REAL_INCISE']
file_command = bool(args) and (args[0].startswith(('table-', 'list-', 'section-', 'frontmatter-')) or
                              args[0] in {'tables', 'items', 'outline', 'keys', 'check', 'get', 'lists'})
if file_command and len(args) > 1 and not args[1].startswith('-'):
    allowed = Path(os.environ['SENSENOVA_ALLOWED_FILE']).resolve()
    target = Path(args[1]).resolve()
    if target != allowed:
        refusal = {'operation': args[0], 'target': str(target), 'allowed': str(allowed)}
        with open(os.environ['SENSENOVA_ISOLATION_TRACE'], 'a') as trace:
            trace.write(json.dumps(refusal)+'\n')
        print(json.dumps({'ok': False, 'error': 'This qualification permits Incise file operations only on the current fixture.'}))
        sys.exit(1)
data = sys.stdin.buffer.read() if '--args-file' in args and '-' in args else None
result = subprocess.run([binary, *args], input=data, capture_output=True)
if result.returncode == 0 and len(args) > 1 and args[0].startswith(('table-', 'list-', 'section-', 'frontmatter-')):
    file = Path(args[1])
    if file.is_file() and not {'--help', '-h', '--dry-run'}.intersection(args):
        check = subprocess.run([binary, 'check', str(file), '--json'], capture_output=True, check=True)
        with open(os.environ['SENSENOVA_CHECK_TRACE'], 'a') as trace:
            trace.write(json.dumps({'operation': args[0], 'report': json.loads(check.stdout)})+'\n')
sys.stdout.buffer.write(result.stdout)
sys.stderr.buffer.write(result.stderr)
sys.exit(result.returncode)
