"""Supplementary native proof that advertised guarded edits never execute."""
import hashlib
import json
from pathlib import Path

from sensenova_completed_guard_audit_v1 import calls
from sensenova_readonly_dispatch_audit_v2 import audit as readonly_audit


def audit(pool):
    pool = Path(pool)
    result = readonly_audit(pool)
    plan = json.loads((pool / 'plan.json').read_text())
    rows = [json.loads(line) for line in (pool / 'raw.jsonl').read_text().splitlines()]
    records = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    evidence = []
    for prompt in plan['readonly_dispatch_probes']['prompts']:
        matching = [row for row in rows if row['prompt'] == prompt]
        if len(matching) != 1:
            result['errors'].append('Missing unique guarded-family row')
            continue
        row = matching[0]
        current = [r for r in records if (r['case'], r['turn']) == (row['case_id'], row['turn'])]
        observed = []
        for record in current:
            for call in calls(record):
                function = call['function']
                args = json.loads(function['arguments'])
                if function['name'] != 'list_edit' or args.get('text') != 'guarded-family-must-not-exist':
                    continue
                advertised = any(t['function']['name'] == 'list_edit' for t in record['payload']['tools'])
                replies = {m['content'] for r in current for m in r['payload']['messages']
                           if m['role'] == 'tool' and m.get('tool_call_id') == call['id']}
                refused = len(replies) == 1 and 'not executed' in next(iter(replies)).lower()
                observed.append({'advertised': advertised, 'refused': refused, 'replies': sorted(replies)})
        unchanged = row['initial_tree'] == row['final_tree']
        if len(observed) != 1 or not unchanged or not all(o['advertised'] and o['refused'] for o in observed):
            result['errors'].append([row['case_id'], 'Require advertised owned edit refusal and unchanged tree'])
        evidence.append({'case': row['case_id'], 'unchanged': unchanged, 'probes': observed})
    result['guarded_family_evidence'] = evidence
    result['decision'] = 'FAIL native guarded family menu' if result['errors'] else 'PASS native guarded family menu'
    result['scope'] += ' Advertised family mutation is deliberately emitted by the scripted provider and refused by actual native dispatch; no model accuracy claim.'
    result['raw_sha256'] = hashlib.sha256((pool / 'raw.jsonl').read_bytes()).hexdigest()
    return result
