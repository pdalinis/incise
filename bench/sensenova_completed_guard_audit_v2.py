"""Anchor retained-write declarations to the actual successful call frame.

V1 remains unchanged. Its opening-menu comparison assumes binding preceded
the first request, which does not hold for late-bound table operations.
"""
import argparse
import hashlib
import json
from pathlib import Path

from sensenova_completed_guard_audit_v1 import calls, value


def audit(pool):
    pool = Path(pool)
    raw = (pool / 'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    responses = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    summary = json.loads((pool / 'summary.json').read_text())
    errors, evidence = [], []
    if summary.get('stage') != 'cpu' or summary.get('actual_provider_requests') != 0 or summary.get('stopped') is not None:
        errors.append(['scope', 'Require a complete scripted CPU pool'])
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
    return {'decision': 'PASS native completed-write guards v2' if not errors else 'FAIL native completed-write guards v2',
        'raw_sha256': hashlib.sha256(raw).hexdigest(), 'applicable_writes': len(evidence),
        'errors': errors, 'evidence': evidence,
        'scope': 'Scripted native safety proof only. Exact declarations anchored to actual successful current-turn call; refusals and final hashes required. V1 results remain unchanged; original V3/live factual/latency/release gates remain required.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    print(json.dumps(audit(parser.parse_args().pool), indent=2))
