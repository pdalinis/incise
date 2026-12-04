"""Recover truncated console receipts only from uniquely bound actual provider history."""
import json
from pathlib import Path
from mellum_hermes_normal_audit_v4 import PREFIXES, check_matches, digest, project_path

MUTATORS = {'table_edit', 'list_edit', 'section_edit', 'frontmatter_edit'}


def decoded(value):
    try:
        return json.loads(value) if isinstance(value, str) else value
    except (TypeError, ValueError):
        return None


def signature(call):
    if not isinstance(call, dict) or call.get('type') != 'function':
        return None
    function = call.get('function')
    if not isinstance(function, dict):
        return None
    args = decoded(function.get('arguments'))
    if not isinstance(args, dict):
        return None
    return function.get('name'), args


def local_invocation(call):
    sig = signature(call)
    if sig is None:
        return None
    name, args = sig
    if name == 'tool_call':
        calls = args.get('calls')
        if (set(args) != {'calls'} or not isinstance(calls, list) or len(calls) != 1
                or not isinstance(calls[0], dict) or set(calls[0]) != {'name', 'arguments'}):
            return None
        name, args = calls[0]['name'], calls[0]['arguments']
    return (name, args) if name in MUTATORS and isinstance(args, dict) else None



def generated_calls(response):
    if response.get('status') != 200:
        return []
    body = response.get('body')
    if not isinstance(body, str) or not response.get('content_type', '').startswith('text/event-stream'):
        return []
    calls, finished, done = {}, False, False
    try:
        for frame in body.replace('\r\n', '\n').split('\n\n'):
            data = '\n'.join(line[5:].lstrip(' ') for line in frame.splitlines() if line.startswith('data:'))
            if not data:
                continue
            if done:
                return []
            if data == '[DONE]':
                done = True
                continue
            value = json.loads(data)
            choices = value.get('choices')
            if choices == []:
                continue
            if not isinstance(choices, list) or len(choices) != 1 or choices[0].get('index') != 0:
                return []
            choice = choices[0]
            if finished:
                return []
            if choice.get('finish_reason') is not None:
                if choice['finish_reason'] != 'tool_calls' or finished:
                    return []
                finished = True
            for fragment in choice.get('delta', {}).get('tool_calls', []):
                index = fragment.get('index')
                if type(index) is not int or index < 0:
                    return []
                call = calls.setdefault(index, {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                if fragment.get('type', 'function') != 'function':
                    return []
                if fragment.get('id') is not None:
                    call['id'] += fragment['id']
                for field in ('name', 'arguments'):
                    part = fragment.get('function', {}).get(field)
                    if part is not None:
                        call['function'][field] += part
        return [calls[i] for i in sorted(calls)] if done and finished else []
    except (KeyError, ValueError, TypeError, AttributeError):
        return []


def recover(row):
    project = Path(row['work']) / 'project'
    queries = row['provider_requests']
    origins = []
    for ordinal, query in enumerate(queries):
        if (query.get('case') != row['case_id'] or query.get('turn') != row['turn']
                or query.get('response', {}).get('status') != 200):
            continue
        for call in generated_calls(query['response']):
            if local_invocation(call):
                origins.append((ordinal, call))
    recovered = []
    for event in row['tool_results']:
        content = event.get('content')
        if (event.get('name') not in MUTATORS or event.get('is_error') is not False
                or event.get('details') != {} or not isinstance(content, str)
                or len(content) != 5003 or not content.endswith('...')):
            continue
        ui_calls = [c for c in row['tool_calls'] if c.get('id') == event.get('tool_call_id')]
        if len(ui_calls) != 1 or local_invocation(ui_calls[0]) is None:
            continue
        ui = local_invocation(ui_calls[0])
        if ui[0] != event['name']:
            continue
        candidates = {}
        for ordinal, query in enumerate(queries):
            if (query.get('case') != row['case_id'] or query.get('turn') != row['turn']
                    or query.get('response', {}).get('status') != 200):
                continue
            previous = {}
            for message in query['payload'].get('messages', []):
                if message.get('role') == 'assistant':
                    for call in message.get('tool_calls', []):
                        previous[call.get('id')] = call
                text = message.get('content')
                if (message.get('role') != 'tool' or not isinstance(text, str)
                        or len(text) <= 5000 or not text.startswith(content[:-3])):
                    continue
                call_id = message.get('tool_call_id')
                paired = previous.get(call_id)
                matches = [c for index, c in origins if index < ordinal and c.get('id') == call_id
                           and signature(c) == signature(paired) and local_invocation(c) == ui]
                if len(matches) != 1:
                    continue
                packet = decoded(text)
                if not isinstance(packet, dict) or packet.get('changed') is not True:
                    continue
                verification = packet.get('verification', {})
                if (verification.get('source') != 'incise-check' or verification.get('verified') is not True
                        or verification.get('exitCode') != 0):
                    continue
                for file, parent in row['checks'].items():
                    if (row['documents'][file] == row['initial_documents'][file]
                            or not check_matches(verification.get('report'), parent, project, file)
                            or packet.get('hash') != parent.get('hash')
                            or project_path(packet.get('path'), project) != project_path(file, project)):
                        continue
                    if not any(w.get('exit') == 0 and len(w.get('argv', [])) > 1
                               and w['argv'][0].startswith(PREFIXES)
                               and not {'--help', '-h', '--dry-run'}.intersection(w['argv'])
                               and project_path(w['argv'][1], project) == project_path(file, project)
                               and check_matches(w.get('check'), parent, project, file)
                               for w in row['incise_cli']):
                        continue
                    candidates[(call_id, digest(text))] = {
                        'console_result_id': event['tool_call_id'], 'tool': event['name'],
                        'wire_tool_call_id': call_id, 'wire_sha256': digest(text),
                        'console_sha256': digest(content), 'file': file,
                        'final_hash': parent['hash'], 'packet': packet}
        if len(candidates) == 1:
            recovered.append(next(iter(candidates.values())))
    return recovered
