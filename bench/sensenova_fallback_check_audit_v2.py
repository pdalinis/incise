"""Independent v2 provenance audit; native paths resolve in recorded project, never observer cwd."""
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


def audit_rows(rows, require_metadata=True):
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
                latest = {}
                for message in messages[:context_index]:
                    if message.get('role') != 'tool':
                        continue
                    value = message.get('content')
                    if isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except ValueError:
                            continue
                    if isinstance(value, dict) and canonical(value) in returned:
                        latest[native_path(value['path'], project)] = value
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
    result = audit_rows(rows, require_metadata=require_metadata)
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
