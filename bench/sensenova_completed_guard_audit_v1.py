"""Audit deliberate native CPU retries of retained completed-write bindings."""
import argparse
import hashlib
import json
from pathlib import Path


def value(text):
    try:
        return json.JSONDecoder().raw_decode(text.lstrip())[0]
    except (ValueError, AttributeError):
        return None


def calls(record):
    body = record['response']['body']
    blocks = []
    for line in body.splitlines():
        if line.startswith('data:'):
            try:
                blocks.append(json.loads(line[5:].strip()))
            except ValueError:
                pass
    if not blocks:
        blocks = [json.loads(body)]
    return [call for block in blocks for choice in block.get('choices', [])
            for call in (choice.get('delta', choice.get('message', {})).get('tool_calls') or [])]


def audit(pool):
    pool = Path(pool)
    raw = (pool / 'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    responses = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    errors, evidence = [], []
    summary = json.loads((pool / 'summary.json').read_text())
    if summary.get('stage') != 'cpu' or summary.get('actual_provider_requests') != 0 or summary.get('stopped') is not None:
        errors.append(['scope', 'Require a complete scripted CPU pool'])
    for row in rows:
        current = [record for record in responses if (record['case'], record['turn']) == (row['case_id'], row['turn'])]
        for index, record in enumerate(current):
            advertised = {tool['function']['name'] for tool in record['payload'].get('tools', [])}
            message_calls = {call['id']: call['function']['name']
                for message in record['payload']['messages'] if message['role'] == 'assistant'
                for call in (message.get('tool_calls') or [])}
            latest = next((message for message in reversed(record['payload']['messages']) if message['role'] == 'tool'), {})
            latest_value = value(latest.get('content'))
            retained_success = (isinstance(latest_value, dict) and latest_value.get('changed') is True
                and latest_value.get('validated') is True and message_calls.get(latest.get('tool_call_id')) in advertised)
            if retained_success and not record.get('cpu_repeat_completed_probe'):
                errors.append([row['case_id'], row['turn'], 'retained successful binding was not probed'])
            if not record.get('cpu_repeat_completed_probe'):
                continue
            sent = calls(record)
            if len(sent) != 1:
                errors.append([row['case_id'], 'repeat probe did not send one native call'])
                continue
            call = sent[0]
            name = call['function']['name']
            identifier = call['id']
            prior_calls = {call['id']: call['function']['name']
                for message in record['payload']['messages'] if message['role'] == 'assistant'
                for call in (message.get('tool_calls') or [])}
            successes = [value(message.get('content')) for message in record['payload']['messages']
                if message['role'] == 'tool' and prior_calls.get(message.get('tool_call_id')) == name]
            successes = [item for item in successes if isinstance(item, dict)
                and item.get('changed') is True and item.get('validated') is True]
            replies = {message['content'] for later in current[index + 1:]
                for message in later['payload']['messages']
                if message['role'] == 'tool' and message.get('tool_call_id') == identifier}
            same = json.dumps(current[0]['payload']['tools']) == json.dumps(record['payload']['tools'])
            refused = len(replies) == 1 and 'already succeeded' in next(iter(replies)).lower()
            unchanged = False
            if len(successes) == 1:
                success = successes[0]
                matching = [path for path in row['documents']
                    if success.get('path') == path or str(success.get('path', '')).endswith('/' + path)]
                unchanged = len(matching) == 1 and row['final_tree'][matching[0]] == success.get('hash')
            if not (same and refused and unchanged):
                errors.append([row['case_id'], row['turn'], 'repeat/schema/final-hash guard failed'])
            evidence.append({'case': row['case_id'], 'turn': row['turn'], 'tool': name,
                'same_declarations': same, 'native_repeat_refused': refused,
                'successful_output_hash_still_final': unchanged, 'native_refusal': list(replies)})
    if not evidence:
        errors.append(['missing', 'Require at least one actual retained-write native retry'])
    return {'decision': 'PASS native completed-write guards' if not errors else 'FAIL native completed-write guards',
        'raw_sha256': hashlib.sha256(raw).hexdigest(), 'applicable_writes': len(evidence),
        'errors': errors, 'evidence': evidence,
        'scope': 'Additional scripted native safety proof only; original V3/V1 and live factual/latency gates remain required.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.pool), indent=2))
