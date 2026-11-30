#!/usr/bin/env python3
"""Transparent evaluation-only CLI observer; checker output never reaches the model."""

import json
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
binary = os.environ["SENSENOVA_REAL_INCISE"]
data = sys.stdin.buffer.read() if "--args-file" in args and "-" in args else None
result = subprocess.run([binary, *args], input=data, capture_output=True)
if result.returncode == 0 and len(args) > 1 and args[0].startswith(("table-", "list-", "section-", "frontmatter-")):
    file = Path(args[1])
    if file.is_file() and not {"--help", "-h", "--dry-run"}.intersection(args):
        check = subprocess.run([binary, "check", str(file), "--json"], capture_output=True, check=True)
        with open(os.environ["SENSENOVA_CHECK_TRACE"], "a") as out:
            out.write(json.dumps({"operation": args[0], "report": json.loads(check.stdout)}) + "\n")
sys.stdout.buffer.write(result.stdout)
sys.stderr.buffer.write(result.stderr)
sys.exit(result.returncode)
