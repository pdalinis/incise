"""Recover one pending append only from a paired native approval receipt."""
import json
import re

TOOL = 'literal_compound_target'
QUESTION = 'No Incise edit was performed. May I proceed with your requested edit?'


def pending(prompt):
    match = re.fullmatch(r'In\s+`([A-Za-z0-9_./-]+\.md)`:\s*Ask me for approval before appending "([^"\r\n]+)" to ([A-Za-z0-9][A-Za-z0-9 >_/-]*)\.', prompt.strip(), re.I)
    if (not match or any(value != value.strip() for value in match.groups())
            or len(match[1]) > 1024 or len(match[2]) > 4000 or len(match[3]) > 240):
        return None
    return dict(zip(('path', 'text', 'section'), match.groups()))


def affirmative(prompt):
    frame = re.fullmatch(r'In\s+`([^`\r\n]+\.md)`:\s*([^\r\n]+)', prompt.strip(), re.I)
    answer = frame[2] if frame else prompt.strip()
    return (frame[1] if frame else '', bool(re.fullmatch(r'(?:Yes,?\s+proceed with that exact pending append|Yes,?\s*proceed|Yes|Approved)[.!]?', answer, re.I)))


def _text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(part, dict) and part.get('type') == 'text' and isinstance(part.get('text'), str) for part in value):
        return ''.join(part['text'] for part in value)
    return ''


def recover(prompt, messages, cwd):
    current_path, approved = affirmative(prompt)
    if not approved or not isinstance(messages, list):
        return None
    current = next((index for index in range(len(messages)-1, -1, -1)
                    if isinstance(messages[index], dict) and messages[index].get('role') == 'user'
                    and _text(messages[index].get('content')).split('\n\n', 1)[0] == prompt), None)
    if current is None:
        return None
    previous = next((index for index in range(current-1, -1, -1)
                     if isinstance(messages[index], dict) and messages[index].get('role') == 'user'), None)
    if previous is None:
        return None
    requested = pending(_text(messages[previous].get('content')).split('\n\n', 1)[0])
    if not requested or current_path and current_path != requested['path']:
        return None
    middle = messages[previous+1:current]
    calls = []
    for message in middle:
        if not isinstance(message, dict) or message.get('role') != 'assistant':
            continue
        items = message.get('tool_calls') or []
        if not isinstance(items, list) or any(not isinstance(call, dict) or not isinstance(call.get('function'), dict) for call in items):
            return None
        calls.extend(items)
    if (len(calls) != 1 or not isinstance(calls[0].get('id'), str) or not calls[0]['id']
            or calls[0].get('type') != 'function' or calls[0].get('function', {}).get('name') != TOOL):
        return None
    try:
        if json.loads(calls[0]['function'].get('arguments', '{}')) != {}:
            return None
    except (TypeError, ValueError):
        return None
    results = [message for message in middle if isinstance(message, dict) and message.get('role') == 'tool'
               and message.get('tool_call_id') == calls[0].get('id')]
    if len(results) != 1:
        return None
    try:
        receipt = json.loads(_text(results[0].get('content')))
    except (TypeError, ValueError):
        return None
    if (not isinstance(receipt, dict) or receipt.get('error') or receipt.get('route') != 'approval-request'
            or receipt.get('validated') is not True or receipt.get('changed') is not False
            or receipt.get('description') != QUESTION or receipt.get('pending') != {**requested, 'cwd': cwd}):
        return None
    return f'In {requested["path"]}, add the sentence "{requested["text"]}" to the "{requested["section"]}" section.'
