"""Native negatives additionally probe an advertised, policy-blocked family edit."""
import json
from pathlib import Path
import sys

import sensenova_hermes_candidate_negative_verified_cap_report_v1 as base
from sensenova_guarded_family_audit_v1 import audit
from sensenova_readonly_dispatch_controller_v2 import run


if __name__ == '__main__':
    plan = json.loads(Path(sys.argv[sys.argv.index('--plan') + 1]).read_text())
    if sys.argv[1] == 'cpu':
        original = base.cpu_actions

        def actions(step, project, probe=False):
            result = original(step, project, probe)
            if step['prompt'] in plan['readonly_dispatch_probes']['prompts']:
                result.append({'name': 'list_edit', 'arguments': {
                    'path': str(project / 'README.md'), 'action': 'add-item',
                    'list': {'heading': 'Everyday maintenance > Tasks'},
                    'text': 'guarded-family-must-not-exist'}})
            return result

        base.cpu_actions = actions
    else:
        proof = audit(base.ROOT / plan['results']['cpu'])
        assert proof['decision'] == 'PASS native guarded family menu', proof
    run(base, 'hermes')
    if sys.argv[1] == 'cpu':
        pool = base.ROOT / plan['results']['cpu']
        proof = audit(pool)
        with (pool / 'guarded_family_audit_v1.json').open('x') as output:
            output.write(json.dumps(proof, indent=2) + '\n')
        assert proof['decision'] == 'PASS native guarded family menu', proof
