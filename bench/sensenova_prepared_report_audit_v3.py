"""V3: independently audit section and table-add native-derived report contracts.

No product imports, edit execution, verdict rewriting or prose grading. Use on
preregistered pools whose successful prepared writes require reports;
ordinary multi-step requests deliberately declining a report are a separate gate.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

from sensenova_verified_promotion_audit_v1 import generated_text

# Independently specified executor-to-report contract, including legacy promotion.
OPERATIONS = {
    'section_rename_target': ('section-rename', 'section-rename'),
    'section_replace_target': ('section-replace-body', 'section-replace-body'),
    'section_append_target': ('section-append', 'section-append'),
    'section_delete_target': ('section-delete-target', 'section-delete'),
    'section_insert_target': ('section-insert', 'section-insert'),
    'section_set_level_target': ('section-set-level-target', 'section-set-level'),
    'table_add_row_target': ('table-add-row-target', 'table-add-row'),
}


def expected_report(row, tool, native):
    route, operation = OPERATIONS[tool]
    assert type(native['exitCode']) is int and native['exitCode'] == 0
    assert native['changed'] is True and native['validated'] is True
    assert native['route'] == route
    inputs = native['resolvedArguments']
    assert isinstance(inputs, dict) and inputs
    if tool == 'table_add_row_target':
        assert set(inputs) == {'table', 'values'}
        address = inputs['table']
        assert isinstance(address, dict) and set(address) == {'heading', 'ordinal'}
        assert isinstance(address['heading'], str) and address['heading'].strip()
        assert type(address['ordinal']) is int and address['ordinal'] >= 0
        values = inputs['values']
        assert ((isinstance(values, list) and len(values) >= 2
                 and all(isinstance(value, str) for value in values))
                or (isinstance(values, dict) and values
                    and all(isinstance(key, str) and key and isinstance(value, str)
                            for key, value in values.items())))
    else:
        assert 'section' in inputs
    verification = native['verification']
    assert verification['source'] == 'incise-check' and verification['verified'] is True
    assert type(verification['exitCode']) is int and verification['exitCode'] == 0
    check = verification['report']
    assert re.fullmatch(r'[0-9a-f]{64}', native['hash']) and check['hash'] == native['hash']
    absolute = os.path.realpath(native['path'])
    assert os.path.realpath(check['path']) == absolute
    project = os.path.realpath(str(Path(row['work']) / 'project'))
    assert os.path.commonpath([absolute, project]) == project
    relative = os.path.relpath(absolute, project)
    assert row['final_tree'][relative] == native['hash']
    assert hashlib.sha256(row['documents'][relative].encode()).hexdigest() == native['hash']
    # The independently collected checker must agree too, including finding
    # addresses/spans; grouped report kinds do not imply target-table locations.
    observed = row['checks'][relative]
    assert os.path.realpath(observed['path']) == absolute
    assert {key: value for key, value in observed.items() if key != 'path'} == {
        key: value for key, value in check.items() if key != 'path'}
    assert isinstance(check['findings'], list)
    groups = {}
    for finding in check['findings']:
        kind = tuple(finding[key] for key in ('code', 'severity', 'repair_class'))
        assert all(isinstance(value, str) and value for value in kind)
        assert kind[1] in {'info', 'warning', 'error'}
        assert kind[2] in {'automatic', 'explicit', 'manual'}
        groups[kind] = groups.get(kind, 0) + 1
    severity = next((s for s in ('error', 'warning', 'info')
                     if any(kind[1] == s for kind in groups)), 'clean')
    assert check['status'] == severity
    return {'status': 'applied', 'file': absolute, 'operation': operation,
            'resolved_input': inputs, 'structural_check': {
                'status': severity, 'finding_count': len(check['findings']), 'findings': [
                    dict(zip(('code', 'severity', 'repair_class'), kind), count=count)
                    for kind, count in groups.items()]}}


def literal_report(payload):
    grammar = payload.get('grammar')
    if not isinstance(grammar, str) or not grammar.startswith('root ::= '):
        return None
    try:
        text = json.loads(grammar.removeprefix('root ::= ').rstrip('\n'))
        value = json.loads(text)
    except (ValueError, TypeError):
        return None
    return (text, value) if isinstance(value, dict) else None


def audit_row(row, actual=False):
    """Require a single exact report for each successful prepared write."""
    assert row['stage'] == ('live' if actual else 'cpu'), 'Wrong row stage'
    native = [(t['name'], t['details']) for t in row['tool_results']
              if t['name'] in OPERATIONS and t.get('is_error') is False
              and t.get('details', {}).get('changed') is True]
    constrained = []
    for q in row['provider_requests']:
        declared = literal_report(q['payload'])
        if declared and declared[1].get('operation') in {v[1] for v in OPERATIONS.values()}:
            constrained.append((q, declared))
    if not native and not constrained:
        return None
    assert len(native) == 1, 'Require exactly one executed prepared write'
    tool, value = native[0]
    report = expected_report(row, tool, value)
    text = json.dumps(report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
    assert constrained, 'Require a prepared report request'
    if actual:
        assert len(constrained) == 1, 'Require exactly one actual prepared report request'
    wire_ids = []
    for request, declared in constrained:
        assert request.get('forwarded_to_model') is actual, 'Wrong native/actual request stage'
        assert request['response']['status'] == 200, 'Report response failed'
        payload = request['payload']
        assert declared == (text, report), 'Report differs from executed native inputs/check'
        assert payload['tool_choice'] == 'none' and payload['grammar_lazy'] is False
        assert payload['chat_template_kwargs'] == {'enable_thinking': False}
        names = [t['function']['name'] for t in payload['tools']]
        assert {'read_file', 'terminal', tool} <= set(names) and names.count(tool) == 1
        # A retained tool-role result must precede the report request. The complete
        # native/wire call execution chain is checked by the separate workflow gate.
        messages = payload['messages']
        first = row['provider_requests'][0]['payload']['messages']
        history_ids = {m.get('tool_call_id') for m in first if m.get('role') == 'tool'}
        calls = {}
        bound = []
        for m in messages:
            if m.get('role') == 'assistant':
                for call in m.get('tool_calls') or []:
                    if call.get('id') not in history_ids:
                        assert call.get('id') not in calls, 'Repeated tool call id'
                        calls[call.get('id')] = call.get('function', {})
            if m.get('role') != 'tool' or m.get('tool_call_id') not in calls:
                continue
            call = calls[m['tool_call_id']]
            if call.get('name') != tool:
                continue
            content = m.get('content')
            try:
                observed = json.loads(content)
            except (ValueError, TypeError):
                continue
            if observed == value and json.loads(call['arguments']) == {}:
                bound.append(m['tool_call_id'])
        assert len(bound) == 1, 'Missing or ambiguous current-turn native tool message'
        if actual:
            assert request['forwarded_to_model'] is True
            assert generated_text(request) == text and row['final_content'] == text
        wire_ids.append(bound[0])
    return {'case': row['case_id'], 'turn': row['turn'], 'tool': tool, 'report': report,
            'wire_call_id': wire_ids[0], 'wire_call_ids': wire_ids,
            'constrained_requests': len(constrained), 'actual_generated_exact': actual}


def audit(pool, actual=False, require_applicable=True):
    pool = Path(pool)
    raw = (pool / 'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    plan = json.loads((pool / 'plan.json').read_text())
    summary = json.loads((pool / 'summary.json').read_text())
    expected = [(case['id'], i + 1) for case in plan['cases'] for i in range(len(case['turns']))]
    observed = [(row['case_id'], row['turn']) for row in rows]
    errors, evidence = [], []
    if (summary['stage'] != ('live' if actual else 'cpu') or summary['stopped'] is not None
            or summary['recorded_turns'] != len(rows)
            or len(observed) != len(set(observed)) or observed != expected):
        errors.append(['scope', 'Require a complete, unique pool of the selected stage'])
    for row in rows:
        try:
            result = audit_row(row, actual)
            if result is not None:
                evidence.append(result)
        except (AssertionError, ValueError, TypeError, KeyError) as error:
            errors.append([row['case_id'], row['turn'], str(error) or type(error).__name__])
    if require_applicable and not evidence:
        errors.append(['missing', 'Require an applicable prepared report'])
    return {'decision': ('FAIL' if errors else 'PASS') + (' actual' if actual else ' native')
                + ' prepared report audit v3', 'raw_sha256': hashlib.sha256(raw).hexdigest(),
            'eligible_writes': len(evidence), 'errors': errors, 'evidence': evidence,
            'scope': 'Exact report/native/check/final-hash and retained current-turn tool-message agreement. '
                'Native audits every retained scripted probe/final request without claiming decoder adherence. Actual requires exactly one forwarded generated response and final equality; scripted native replies '
                'do not prove decoder adherence. Full native execution/wire provenance, independent edit '
                'correctness, every other generated claim, approval, continuation and latency gates remain separate.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    parser.add_argument('--actual', action='store_true')
    parser.add_argument('--allow-none', action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(args.pool, args.actual, not args.allow_none), indent=2))
