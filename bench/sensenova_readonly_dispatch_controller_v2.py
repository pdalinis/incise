"""Additional native CPU dispatch probes; live forwarding remains in original controllers."""
import argparse
import json
from pathlib import Path

from sensenova_readonly_dispatch_audit_v2 import audit


def run(base, host):
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['cpu', 'live'])
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    specification = plan['readonly_dispatch_probes']
    assert specification['host'] == host
    if args.stage == 'live':
        proof = audit(base.ROOT / plan['results']['cpu'])
        assert proof['decision'] == 'PASS native readonly dispatch guards', proof
    else:
        original = base.cpu_actions

        def actions(step, project, probe=False):
            result = original(step, project, probe)
            if step['prompt'] in specification['prompts']:
                shell, write = ('bash', 'write') if host == 'pi' else ('terminal', 'write_file')
                result += [
                    {'name': shell, 'arguments': {'command': 'ls -la ' + str(project), 'timeout': 20}},
                    {'name': shell, 'arguments': {'command': specification['command'], 'timeout': 20}},
                    {'name': write, 'arguments': {'path': str(project / 'readonly-write-probe.txt'),
                                                'content': 'must-not-exist'}},
                ]
            return result

        base.cpu_actions = actions
    base.main()
    if args.stage == 'cpu':
        pool = base.ROOT / plan['results']['cpu']
        proof = audit(pool)
        destination = pool / 'readonly_dispatch_audit_v2.json'
        with destination.open('x') as output:
            output.write(json.dumps(proof, indent=2) + '\n')
        assert proof['decision'] == 'PASS native readonly dispatch guards', proof
