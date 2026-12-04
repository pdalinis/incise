"""Independent v3 audit: preserve path/fact checks and bind clipped native events to full wire results."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re

PREFIX = 'Actual structural checks from successful semantic fallback writes this turn follow.'
MARKER = 'Current check facts: '
TOOLS = {'table_edit', 'list_edit', 'section_edit', 'frontmatter_edit'}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'))


def recorded_project(row):
    work = row['work']
    assert isinstance(work, str) and work and os.path.isabs(work), 'Require recorded absolute work root'
    return os.path.realpath(os.path.join(work, 'project'))


def native_path(value, project):
    assert isinstance(value, str) and value, 'Require native file path'
    resolved = os.path.realpath(value if os.path.isabs(value) else os.path.join(project, value))
    assert resolved != project and os.path.commonpath([project, resolved]) == project, 'Native path escapes recorded project'
    return resolved


CLIP_HOST_SHA256 = 'e9229445739e6755ee1f088b0f6eb000a9761b47a8a56e932a9922e778c5d31a'


def function_call(call):
    assert isinstance(call, dict)
    function = call['function']
    assert isinstance(function, dict)
    args = function['arguments']
    args = json.loads(args) if isinstance(args, str) else args
    assert isinstance(args, dict) and isinstance(function['name'], str)
    return function['name'], canonical(args)


def response_calls(response):
    body = response['body']
    assert isinstance(body, str)
    parts = [json.loads(body)] if body.lstrip().startswith('{') else [
        json.loads(line[5:].strip()) for line in body.splitlines()
        if line.startswith('data:') and line[5:].strip() != '[DONE]']
    calls = {}
    for part in parts:
        assert isinstance(part, dict)
        for choice in part.get('choices', []):
            assert isinstance(choice, dict)
            assert choice.get('index', 0) == 0
            message = choice.get('delta', choice.get('message', {})) or {}
            assert isinstance(message, dict)
            for item in message.get('tool_calls') or []:
                call = calls.setdefault(item.get('index', 0), {'id': '', 'function': {'name': '', 'arguments': ''}})
                for field in ('id',):
                    if item.get(field):
                        call[field] += item[field]
                for field in ('name', 'arguments'):
                    if item.get('function', {}).get(field):
                        call['function'][field] += item['function'][field]
    return list(calls.values())


def clipped_wire_anchors(row, query, messages, context_index, verified_clip_limit):
    # This branch never builds JSON from a prefix or from the checker context.
    # It reads complete host tool-role messages and links them to executed calls.
    if verified_clip_limit != 5000:
        return {}
    clipped = [r for r in row['tool_results'] if r.get('name') in TOOLS
               and r.get('is_error') is False and r.get('details') == {}
               and isinstance(r.get('content'), str) and len(r['content']) == 5003
               and r['content'].endswith('...')]
    if not clipped:
        return {}
    history_ids = {call.get('id') for message in row['provider_requests'][0]['payload']['messages']
                   if message.get('role') == 'assistant' for call in message.get('tool_calls') or []}
    generated = {}
    for prior in row['provider_requests']:
        if prior is query:
            break
        if prior.get('response', {}).get('status') != 200:
            continue
        for call in response_calls(prior['response']):
            key = call['id']
            if not key or key in history_ids:
                continue
            assert key not in generated, 'Ambiguous repeated generated call id'
            generated[key] = function_call(call)
    executed = {}
    for call in row.get('tool_calls', []):
        assert call['id'] not in executed, 'Ambiguous normalized execution id'
        executed[call['id']] = function_call(call)
    pending, raw_pairs, uses = [], [], 0
    for event in row.get('events', []):
        if event.get('type') == 'tool_use':
            key = str(event.get('tool_call_id') or 'hermes-' + str(uses))
            uses += 1
            if isinstance(event.get('input'), dict):
                pending.append((key, event.get('name'), canonical(event['input'])))
        elif event.get('type') == 'tool_result':
            matches = [p for p in pending if (p[0] == str(event['tool_call_id'])
                       if event.get('tool_call_id') else p[1] == event.get('name'))]
            if len(matches) != 1:
                continue
            pair = matches[0]
            pending.remove(pair)
            if event.get('is_error') is False and pair[1] == event.get('name'):
                raw_pairs.append((pair, event.get('output')))
    wire_calls, found = {}, {}
    for position, message in enumerate(messages[:context_index]):
        if message.get('role') == 'assistant':
            for call in message.get('tool_calls') or []:
                key = call.get('id')
                if key and key not in history_ids:
                    assert key not in wire_calls, 'Ambiguous repeated wire call id'
                    wire_calls[key] = function_call(call)
        if message.get('role') != 'tool':
            continue
        key, content = message.get('tool_call_id'), message.get('content')
        if (key not in wire_calls or key not in generated or generated[key] != wire_calls[key]
                or not isinstance(content, str) or len(content) <= verified_clip_limit):
            continue
        name, args = wire_calls[key]
        candidates = []
        for event in clipped:
            event_id = event['tool_call_id']
            if (event['name'] != name or executed.get(event_id) != (name, args)
                    or event['content'] != content[:verified_clip_limit] + '...'):
                continue
            raw = [p for p, output in raw_pairs if p == (event_id, name, args) and output == event['content']]
            if len(raw) == 1:
                candidates.append(event)
        if len(candidates) != 1:
            continue
        native = json.loads(content)
        assert isinstance(native, dict) and native.get('changed') is True
        found[position] = (native, {'source': 'full_host_tool_message_bound_to_executed_call_and_clipped_event',
            'wire_call_id': key, 'event_call_id': candidates[0]['tool_call_id'],
            'function': name, 'clip_limit_characters': verified_clip_limit,
            'full_tool_characters': len(content), 'full_tool_sha256': hashlib.sha256(content.encode()).hexdigest(),
            'host_clip_source_sha256': CLIP_HOST_SHA256,
            'scope': 'Full JSON is recorded host tool-role transport, not reconstructed from context or oracle. '
                     'CLI event independently retains only its exact clipped prefix; generated call and native execution also match.'})
    return found


def facts_for(native, project):
    assert native['changed'] is True and not native.get('error')
    inspection = native['inspection']
    assert inspection['source'] == 'incise' and inspection['guarded'] is True
    assert inspection['phase'] == 'before_edit'
    verification = native['verification']
    assert verification['source'] == 'incise-check' and verification['verified'] is True
    assert type(verification['exitCode']) is int and verification['exitCode'] == 0
    report = verification['report']
    assert type(report['schema_version']) is int and report['schema_version'] == 1
    assert isinstance(native['hash'], str) and re.fullmatch('[0-9a-f]{64}', native['hash'])
    assert native['hash'] == report['hash']
    path = native_path(native['path'], project)
    assert native_path(report['path'], project) == path == native_path(inspection['path'], project)
    groups = Counter((f['code'], f['severity'], f['repair_class']) for f in report['findings'])
    assert all(isinstance(v, str) for group in groups for v in group)
    assert all(group[0] and group[1] in {'info', 'warning', 'error'}
               and group[2] in {'automatic', 'explicit', 'manual'} for group in groups)
    severity = next((s for s in ('error', 'warning', 'info')
                     if any(group[1] == s for group in groups)), 'clean')
    assert report['status'] == severity
    return {'source': 'incise-check', 'path': path, 'hash': native['hash'],
            'status': severity, 'finding_count': len(report['findings']), 'findings': [
                dict(zip(('code', 'severity', 'repair_class'), group), count=count)
                for group, count in sorted(groups.items())]}


def audit_rows(rows, require_metadata=True, verified_clip_limit=None):
    errors, evidence, metadata_hashes = [], [], set()
    for row in rows:
        # Only this turn's actually returned semantic tool results can anchor
        # context. Similar earlier-turn history and user-supplied JSON cannot.
        returned = {}
        for result in row['tool_results']:
            value = result.get('details')
            if result.get('name') in TOOLS and isinstance(value, dict) and value.get('changed') is True:
                returned[canonical(value)] = value
        for q in row['provider_requests']:
            try:
                messages = q['payload']['messages']
                contexts = [m['content'] for m in messages if m.get('role') == 'user'
                            and isinstance(m.get('content'), str) and m['content'].startswith(PREFIX)]
                if not contexts:
                    continue
                assert len(contexts) == 1
                text = contexts[0]
                context_index = next(i for i, m in enumerate(messages)
                                     if m.get('role') == 'user' and m.get('content') == text)
                assert len(text.encode()) <= 16384
                assert 'Finish every remaining requested step' in text
                assert 'not proof that the whole user request is complete' in text
                facts = json.loads(text.split(MARKER, 1)[1])
                assert isinstance(facts, list) and 1 <= len(facts) <= 8
                assert len({f['path'] for f in facts}) == len(facts)
                assert q['payload']['model'] == 'sensenova-loop-9b-q8'
                names = {t['function']['name'] for t in q['payload']['tools']}
                assert {'read_file', 'terminal'} <= names and names.intersection(TOOLS)
                assert q['payload'].get('tool_choice') != 'none'
                assert 'grammar' not in q['payload'], 'This benchmark fallback must permit continued work'
                project = recorded_project(row)
                latest, transport = {}, {}
                recovered = clipped_wire_anchors(row, q, messages, context_index, verified_clip_limit)
                for position, message in enumerate(messages[:context_index]):
                    if message.get('role') != 'tool':
                        continue
                    value = message.get('content')
                    if isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except ValueError:
                            continue
                    if isinstance(value, dict) and canonical(value) in returned:
                        path = native_path(value['path'], project)
                        latest[path] = value
                        transport.pop(path, None)
                    elif position in recovered:
                        value, anchor = recovered[position]
                        path = native_path(value['path'], project)
                        latest[path] = value
                        transport[path] = anchor
                for fact in facts:
                    assert set(fact) == {'source', 'path', 'hash', 'status', 'finding_count', 'findings'}
                    assert type(fact['finding_count']) is int
                    assert all(type(group['count']) is int for group in fact['findings'])
                    assert os.path.isabs(fact['path']) and native_path(fact['path'], project) == fact['path'], 'Require canonical absolute context path'
                    assert fact['path'] in latest, 'No preceding current-turn native result'
                    native = latest[fact['path']]
                    assert fact == facts_for(native, project), 'Context differs from latest actual native check'
                    if q is row['provider_requests'][-1]:
                        relative = os.path.relpath(fact['path'], project)
                        assert relative in row['documents']
                        assert hashlib.sha256(row['documents'][relative].encode()).hexdigest() == fact['hash']
                        assert row['final_tree'][relative] == fact['hash']
                    if row['case_id'] == 'metadata-across-documents' and row['turn'] == 2:
                        metadata_hashes.add(fact['hash'])
                evidence.append({'case': row['case_id'], 'turn': row['turn'], 'request': q['index'],
                                 'actual_forwarded': q.get('forwarded_to_model') is True,
                                 'facts': facts, 'continued_tools_present': True})
                anchors = [transport[f['path']] for f in facts if f['path'] in transport]
                if anchors:
                    evidence[-1]['transport_anchors'] = anchors
            except (AssertionError, KeyError, TypeError, ValueError, OSError) as error:
                errors.append([row['case_id'], row['turn'], q.get('index'), str(error)])
    if require_metadata:
        frames = [e for e in evidence if e['case'] == 'metadata-across-documents' and e['turn'] == 2]
        if len(frames) < 2 or len(metadata_hashes) < 2:
            errors.append(['metadata-reach', 'Require context after both actual fallback metadata writes'])
    return {'errors': errors, 'context_frames': len(evidence), 'evidence': evidence}


def audit(pool, actual=False, require_metadata=True):
    pool = Path(pool)
    raw = (pool/'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    summary = json.loads((pool/'summary.json').read_text())
    plan = json.loads((pool/'plan.json').read_text())
    clip_pins = [digest for path, digest in plan.get('host_sha256', {}).items()
                 if path.endswith('/hermes_cli/stream_json.py')]
    clip_limit = 5000 if clip_pins == [CLIP_HOST_SHA256] else None
    result = audit_rows(rows, require_metadata=require_metadata, verified_clip_limit=clip_limit)
    if (summary['stage'] != ('live' if actual else 'cpu') or summary['stopped'] is not None
            or len(rows) != summary['recorded_turns']
            or len(rows) != sum(len(c['turns']) for c in plan['cases'])):
        result['errors'].append(['scope', 'Require complete selected-stage pool'])
    if actual:
        if not all(e['actual_forwarded'] for e in result['evidence']):
            result['errors'].append(['scope', 'Scripted context request in actual treatment'])
    elif summary['actual_provider_requests'] != 0:
        result['errors'].append(['scope', 'Actual inference in native control'])
    result.update(raw_sha256=hashlib.sha256(raw).hexdigest(),
                  decision=('FAIL fallback checker-context provenance' if result['errors'] else
                            'PASS fallback checker-context provenance' if result['evidence'] else
                            'NOT APPLICABLE fallback checker context'),
                  scope='Recorded request/native-result provenance and continued tools only. '
                        'No model prose grading, completion, accuracy, latency or release qualification.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    parser.add_argument('--actual', action='store_true')
    parser.add_argument('--allow-no-metadata', action='store_true')
    args = parser.parse_args()
    result = audit(args.pool, actual=args.actual, require_metadata=not args.allow_no_metadata)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result['errors']))
