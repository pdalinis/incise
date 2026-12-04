"""Replay actual native history, including a direct reply without tool messages."""
import argparse
import hashlib
import json
from pathlib import Path

from sensenova_guarded_family_prefix_v1 import audit as legacy_audit, timings


def actual_final(record):
    if not record.get('forwarded_to_model') or record.get('response', {}).get('status') != 200:
        return None
    body = record['response']['body']
    blocks = []
    if body.lstrip().startswith('{'):
        blocks.append(json.loads(body))
    else:
        for line in body.splitlines():
            if line.startswith('data:') and line[5:].strip() != '[DONE]':
                blocks.append(json.loads(line[5:].strip()))
    content, stopped = [], False
    for block in blocks:
        for choice in block.get('choices', []):
            if choice.get('index', 0) != 0:
                continue
            value = choice.get('delta', choice.get('message', {}))
            if value.get('tool_calls'):
                return None
            text = value.get('content')
            if text is not None:
                if not isinstance(text, str):
                    return None
                content.append(text)
            stopped |= choice.get('finish_reason') == 'stop'
    reply = ''.join(content)
    return reply if stopped and reply.strip() else None


def direct_reply_history(first, resumed, reply, followup):
    initial = first['payload']['messages']
    history = resumed['payload']['messages']
    if ([m.get('role') for m in initial] != ['system', 'user', 'user']
            or [m.get('role') for m in history] != ['system', 'user', 'assistant', 'user']):
        return False
    context = initial[2].get('content')
    user = initial[1].get('content')
    return (isinstance(context, str) and bool(context.strip()) and isinstance(user, str)
            and user.endswith('\n\n' + context) and initial[:2] == history[:2]
            and not history[2].get('tool_calls') and not history[3].get('tool_calls')
            and actual_final(first) == reply == history[2].get('content')
            and history[3].get('content') == followup)


def audit(pool):
    pool = Path(pool)
    records = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    rows = [json.loads(line) for line in (pool / 'raw.jsonl').read_text().splitlines()]
    summary = json.loads((pool / 'summary.json').read_text())
    evidence, errors = [], []
    for case in ['table-read-then-update', 'task-idempotence']:
        turns = [[r for r in records if r['case'] == case and r['turn'] == n] for n in [1, 2]]
        case_rows = [r for r in rows if r['case_id'] == case]
        if not all(turns) or len(case_rows) != 2 or [r['turn'] for r in case_rows] != [1, 2]:
            errors.append([case, 'Missing paired actual native turns'])
            continue
        first, resumed = turns[0][0], turns[1][0]
        same_tools = first['payload']['tools'] == resumed['payload']['tools']
        system = lambda r: [m for m in r['payload']['messages'] if m['role'] == 'system']
        same_system = system(first) == system(resumed)
        initial = turns[0][-1]['payload']['messages']
        prefix = len(initial) >= 4 and initial[:4] == resumed['payload']['messages'][:4]
        mode = 'original first-four input messages'
        if not prefix and len(turns[0]) == 1 and not case_rows[0]['tool_calls']:
            prefix = direct_reply_history(first, resumed, case_rows[0]['final_content'], case_rows[1]['prompt'])
            mode = 'entire persistent direct-reply transcript, duplicated ephemeral context excluded'
        stats = timings(resumed)
        cached = stats.get('cache_n', 0)
        if not same_tools or not same_system or not prefix:
            errors.append([case, 'Native declarations/system/persistent transcript differ'])
        if (not first.get('forwarded_to_model') or not resumed.get('forwarded_to_model')
                or type(cached) is not int or cached < 4000):
            errors.append([case, 'Require actual first/resumed model requests and >=4000 cached tokens'])
        evidence.append({'case': case, 'exact_tools_equal': same_tools, 'exact_system_equal': same_system,
                         'exact_persistent_history': prefix, 'history_mode': mode,
                         'resumed_first_request_index': resumed['index'], 'timings': stats})
    if (summary.get('stage') != 'live' or summary.get('stopped') is not None
            or summary.get('recorded_turns') != 4 or len(rows) != 4):
        errors.append('Require complete four-turn live pool')
    legacy = legacy_audit(pool)
    return {'decision': 'FAIL native guarded family transcript' if errors else 'PASS native guarded family transcript',
            'errors': errors, 'evidence': evidence, 'legacy_decision': legacy['decision'],
            'legacy_errors_preserved': legacy['errors'],
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'responses_sha256': hashlib.sha256((pool / 'responses.jsonl').read_bytes()).hexdigest(),
            'scope': 'Supplementary replay-only native cache mechanism. Original first-four metric retained. All factual/intent checks, cache thresholds, V3/V1 and full56 latency gates remain required; no causal speed or independent accuracy claim.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    result = audit(parser.parse_args().pool)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result['errors']))
