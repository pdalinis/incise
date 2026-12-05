"""Reproduce every expected edit through the measured CLI before any model exposure."""
from pathlib import Path
import datetime
import hashlib
import json
import shutil
import subprocess

ROOT = Path.cwd()
OUT = Path(__file__).parent
folder = Path('bench/synthetic/mellum-kb-independent6-v1-20261204')
casespath = folder / 'cases.json'
cases = json.loads(casespath.read_text())['cases']
binary = ROOT / 'target/debug/incise'
work = Path('/private/tmp/incise-mellum-independent6-oracle-v1')
assert not work.exists()
work.mkdir()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
originals = {str(p): sha(p) for p in folder.iterdir() if p.is_file()}
receipts, outcomes = [], []


def call(case, command, path, args=None, guard=None):
    argv = [str(binary), command, str(path)]
    if args is not None:
        argv += ['--args', json.dumps(args)]
    if guard:
        argv += ['--if-match', guard]
    argv += ['--json']
    result = subprocess.run(argv, capture_output=True, text=True)
    assert result.returncode == 0, (case, argv, result.stdout, result.stderr)
    packet = json.loads(result.stdout)
    receipts.append({'case': case, 'argv': argv, 'result': packet})
    return packet


for case in cases:
    destination = work / (case['id'] + '.md')
    shutil.copyfile(case['fixture'], destination)
    for operation in case['expected_operations']:
        command, args = operation['operation'], dict(operation['arguments'])
        reader = 'keys' if command.startswith('frontmatter-') else 'tables' if command.startswith('table-') else 'lists' if command.startswith('list-') else 'outline'
        inspected = call(case['id'], reader, destination)
        assert inspected['hash'] == sha(destination)
        if reader in {'tables', 'lists'}:
            detail = call(case['id'], 'rows' if reader == 'tables' else 'items', destination,
                          {'table' if reader == 'tables' else 'list': args['table' if reader == 'tables' else 'list']})
            assert detail['hash'] == inspected['hash']
        if command == 'section-replace-body':
            args['text'] = args.pop('body')
        changed = call(case['id'], command, destination, args, inspected['hash'])
        checked = call(case['id'], 'check', destination)
        assert checked['hash'] == changed['hash'] == sha(destination)
    checked = call(case['id'], 'check', destination)
    assert checked['hash'] == sha(destination) == case['expected_sha256'], case['id']
    outcomes.append({'case_id': case['id'], 'expected_sha256': case['expected_sha256'],
                     'actual_sha256': sha(destination), 'check_status': checked['status'], 'operations': len(case['expected_operations'])})

assert all(sha(p) == digest for p, digest in originals.items())
mirror = Path('bench/synthetic/mellum-hermes-normal-independent6-v1-20261204')
assert not mirror.exists()
mirror.mkdir()
for file in folder.glob('*.md'):
    shutil.copyfile(file, mirror / file.name)
for name in ['AGENTS.md', 'configuration.json']:
    shutil.copyfile(Path('bench/synthetic/mellum-hermes-normal-independent4-v1-20261204') / name, mirror / name)
assert all((mirror / p.name).read_bytes() == p.read_bytes() for p in folder.glob('*.md'))
(OUT / 'cli-oracle-receipts.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in receipts))
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'All36 independent Python full-file expected outcomes reproduced through actual hash-guarded measured CLI and final-hash checker on copies. Includes policy/read-only unchanged files. No model calls;not model accuracy qualification.',
          'cases': 36, 'pass': len(outcomes), 'operations': sum(x['operations'] for x in outcomes),
          'receipts': len(receipts), 'outcomes': outcomes, 'source_sha256': originals,
          'hermes_fixture_sha256': {str(p): sha(p) for p in mirror.iterdir()},
          'host_documents_byte_identical': True, 'guidance_and_configuration': 'Copied unchanged from prior normal Hermes fixture;no model-facing instruction tuning.',
          'binary_sha256': sha(binary), 'producer_sha256': sha(__file__), 'actual_model_calls': 0, 'candidate_gate': False}
(OUT / 'oracle-verification.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({key: report[key] for key in ['cases', 'pass', 'operations', 'receipts', 'actual_model_calls']}))
