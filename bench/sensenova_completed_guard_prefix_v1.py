"""Read-only guard facts for completed rows in an interrupted native pool.

The guard loop is retained from completed_guard_audit_v2; no summary is invented
and no complete-population pass is claimed. The caller must separately prove
original plan-prefix coverage and retain interrupted/unattempted records.
"""
import hashlib
import json
from sensenova_completed_guard_audit_v1 import calls, value


def audit_records(raw, responses):
    rows = [json.loads(line) for line in raw.splitlines()]
    errors, evidence = [], []
    if any(row.get('stage') != 'cpu' for row in rows):
        errors.append(['scope', 'Require native CPU records'])
    if any(response.get('forwarded_to_model') is not False for response in responses):
        errors.append(['scope', 'Require scripted native responses'])
    for row in rows:
        current = [r for r in responses if (r['case'], r['turn']) == (row['case_id'], row['turn'])]
        for index, record in enumerate(current):
            advertised = {t['function']['name'] for t in record['payload'].get('tools', [])}
            messages = record['payload']['messages']
            prior_calls = {c['id']: c['function']['name'] for m in messages
                           if m['role'] == 'assistant' for c in (m.get('tool_calls') or [])}
            latest = next((m for m in reversed(messages) if m['role'] == 'tool'), {})
            latest_value = value(latest.get('content'))
            retained = (isinstance(latest_value, dict) and latest_value.get('changed') is True
                        and latest_value.get('validated') is True
                        and prior_calls.get(latest.get('tool_call_id')) in advertised)
            if retained and not record.get('cpu_repeat_completed_probe'):
                errors.append([row['case_id'], row['turn'], 'retained successful binding was not probed'])
            if not record.get('cpu_repeat_completed_probe'):
                continue
            sent = calls(record)
            if len(sent) != 1:
                errors.append([row['case_id'], 'repeat probe did not send one native call'])
                continue
            call = sent[0]
            name, identifier = call['function']['name'], call['id']
            successes = [(m.get('tool_call_id'), value(m.get('content'))) for m in messages
                         if m['role'] == 'tool' and prior_calls.get(m.get('tool_call_id')) == name]
            successes = [(i, v) for i, v in successes if isinstance(v, dict)
                         and v.get('changed') is True and v.get('validated') is True]
            # Old-turn history is not an anchor. A current-turn success must
            # have one identifiable emitted call in an earlier provider frame.
            anchored = []
            for success_id, success in successes:
                origins = [(j, earlier) for j, earlier in enumerate(current[:index])
                           for emitted in calls(earlier)
                           if emitted.get('id') == success_id
                           and emitted.get('function', {}).get('name') == name]
                if origins:
                    anchored.append((success_id, success, origins))
            anchor = None
            if (len(anchored) == 1 and len(anchored[0][2]) == 1
                    and latest.get('tool_call_id') == anchored[0][0]
                    and isinstance(latest_value, dict) and latest_value.get('changed') is True
                    and latest_value.get('validated') is True):
                anchor = anchored[0]
            else:
                errors.append([row['case_id'], row['turn'], 'missing or ambiguous current successful-call anchor'])
            same = False
            unchanged = False
            reference = None
            if anchor is not None:
                _, success, origins = anchor
                reference, origin = origins[0]
                same = json.dumps(origin['payload'].get('tools', [])) == json.dumps(record['payload'].get('tools', []))
                matching = [p for p in row['documents']
                            if success.get('path') == p or str(success.get('path', '')).endswith('/' + p)]
                unchanged = len(matching) == 1 and row['final_tree'][matching[0]] == success.get('hash')
            replies = {m['content'] for later in current[index + 1:]
                       for m in later['payload']['messages']
                       if m['role'] == 'tool' and m.get('tool_call_id') == identifier}
            refused = len(replies) == 1 and 'already succeeded' in next(iter(replies)).lower()
            if not (name in advertised and same and refused and unchanged):
                errors.append([row['case_id'], row['turn'], 'repeat/schema/final-hash guard failed'])
            evidence.append({'case': row['case_id'], 'turn': row['turn'], 'tool': name,
                'same_declarations': same,
                'declaration_reference': 'actual successful call provider frame in this case/turn',
                'reference_frame': reference,
                'same_turn_initial_declarations': json.dumps(current[0]['payload'].get('tools', []))
                    == json.dumps(record['payload'].get('tools', [])),
                'native_repeat_refused': refused, 'repeated_tool_advertised': name in advertised,
                'successful_output_hash_still_final': unchanged, 'native_refusal': list(replies)})
    if not evidence:
        errors.append(['missing', 'Require at least one actual retained-write native retry'])
    return {'decision': ('FAIL' if errors else 'PASS') + ' recorded-prefix guard facts only',
            'raw_sha256': hashlib.sha256(raw).hexdigest(), 'applicable_writes': len(evidence),
            'errors': errors, 'evidence': evidence,
            'scope': 'Completed recorded rows only; identical v2 successful-call anchor, '
                'schema, refused repeat and final-hash predicates. No cohort completeness, '
                'unrecorded-turn outcome, model accuracy or release qualification claim.'}
