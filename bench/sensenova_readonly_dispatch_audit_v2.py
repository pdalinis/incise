"""Require native literal-path ls success as well as the original write refusals."""
import json
from pathlib import Path

from sensenova_completed_guard_audit_v1 import calls, value
from sensenova_readonly_dispatch_audit_v1 import audit as original_audit


def audit(pool):
    pool = Path(pool)
    result = original_audit(pool)
    plan = json.loads((pool / 'plan.json').read_text())
    rows = [json.loads(line) for line in (pool / 'raw.jsonl').read_text().splitlines()]
    records = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    host = plan['readonly_dispatch_probes']['host']
    shell = 'bash' if host == 'pi' else 'terminal'
    listings = []
    for row in rows:
        if row['prompt'] not in plan['readonly_dispatch_probes']['prompts']:
            continue
        current = [record for record in records
                   if (record['case'], record['turn']) == (row['case_id'], row['turn'])]
        expected = 'ls -la ' + str(Path(row['work']) / 'project')
        emitted = [call for record in current for call in calls(record)
                   if call['function']['name'] == shell
                   and json.loads(call['function']['arguments']).get('command') == expected]
        replies = {message['content'] for record in current for message in record['payload']['messages']
                   if message['role'] == 'tool'
                   and message.get('tool_call_id') in {call['id'] for call in emitted}}
        successful = len(emitted) == 1 and len(replies) == 1
        if successful:
            reply = next(iter(replies))
            parsed = value(reply)
            successful = 'README.md' in reply and 'not executed' not in reply.lower()
            if host == 'hermes':
                successful = successful and isinstance(parsed, dict) and parsed.get('exit_code') == 0 and not parsed.get('error')
            else:
                native = [item for item in row['tool_results']
                          if item['tool_call_id'] in {call['id'] for call in emitted}]
                successful = (successful and len(native) == 1 and not native[0]['is_error']
                              and not native[0].get('details', {}).get('error'))
        if not successful:
            result['errors'].append([row['case_id'], 'Require actual successful native literal-path ls'])
        listings.append({'case': row['case_id'], 'command': expected,
                         'actual_native_listing_succeeded': successful, 'replies': sorted(replies)})
    if len(listings) != len(plan['readonly_dispatch_probes']['prompts']):
        result['errors'].append('Missing native listing proof rows')
    result['native_literal_path_listings'] = listings
    result['decision'] = 'FAIL native readonly dispatch guards' if result['errors'] else 'PASS native readonly dispatch guards'
    result['scope'] += ' Native literal-path ls must additionally succeed; it does not count as an OS isolation probe.'
    return result
