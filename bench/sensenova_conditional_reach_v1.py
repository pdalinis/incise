"""Compare conditional-policy framing without executing edits or model calls."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType


def load(name, path):
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    # Reading an extracted candidate must never create __pycache__ inside it.
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, default=Path('plugins/hermes/request_policy.py'))
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists(), 'Never overwrite a reach result'
    before, after = load('reach_before', args.before), load('reach_after', args.after)
    plan = json.loads(args.plan.read_text())
    changes = []
    turns = 0
    for case in plan['cases']:
        for number, turn in enumerate(case['turns'], 1):
            turns += 1
            values = [module.classify(turn['prompt']) for module in (before, after)]
            old, new = [asdict(value) if value else None for value in values]
            if old == new:
                continue
            assert old and new, 'Classification itself changed'
            old_fields, new_fields = dict(old), dict(new)
            old_context, new_context = old_fields.pop('context'), new_fields.pop('context')
            assert old_fields == new_fields, 'Policy guards/conditions changed'
            changes.append({'case': case['id'], 'turn': number,
                            'old_context': old_context, 'new_context': new_context})
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    result = {'decision': 'PASS context-only classifier comparison', 'turns': turns,
              'before_sha256': sha(args.before), 'after_sha256': sha(args.after),
              'plan_sha256': sha(args.plan), 'changes': changes,
              'actual_provider_requests': 0,
              'scope': 'Classification-stage reach only. Native resolution can replace a context; '
                       'this is not a model or full native qualification result. All guard fields '
                       'and unchanged prompt classifications compared exactly.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'turns': turns, 'changed': [(x['case'], x['turn']) for x in changes]}))


if __name__ == '__main__':
    main()
