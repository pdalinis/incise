"""Validate report wire provenance; never modify requests, replies or verdicts."""
import argparse
import hashlib
import json
import os
from pathlib import Path

TOOL = 'section_set_level_target'


def generated_text(record):
    response = record['response']
    body = response['body']
    parts = ([json.loads(line[6:]) for line in body.splitlines()
              if line.startswith('data: ') and line[6:] != '[DONE]']
             if response['content_type'].startswith('text/event-stream') else [json.loads(body)])
    text, finish = [], []
    for part in parts:
        for choice in part.get('choices', []):
            assert choice.get('index', 0) == 0
            delta = choice.get('delta', choice.get('message', {}))
            if choice.get('finish_reason') is not None:
                finish.append(choice['finish_reason'])
            for key, value in delta.items():
                if key == 'role':
                    assert value == 'assistant'
                elif key == 'content':
                    assert value is None or isinstance(value, str)
                    if value is not None:
                        text.append(value)
                else:
                    assert value in (None, '', []), ('Extra generated field', key, value)
    assert finish == ['stop'], finish
    return ''.join(text)


def expected_report(row, native):
    assert type(native['exitCode']) is int and native['exitCode'] == 0
    assert native['changed'] is True and native['validated'] is True
    assert native['route'] == 'section-set-level-target'
    inputs = native['resolvedArguments']
    assert set(inputs) == {'section', 'level', 'subtree'} and inputs['subtree'] is True
    assert isinstance(inputs['section'], str) and type(inputs['level']) is int and 1 <= inputs['level'] <= 6
    verification = native['verification']
    check = verification['report']
    assert verification['source'] == 'incise-check' and verification['verified'] is True and verification['exitCode'] == 0
    assert check['hash'] == native['hash'] and check['status'] in {'clean', 'info', 'warning', 'error'}
    absolute = os.path.realpath(native['path'])
    assert os.path.realpath(check['path']) == absolute
    project = os.path.realpath(str(Path(row['work'])/'project'))
    relative = os.path.relpath(absolute, project)
    assert relative in row['documents'] and row['final_tree'][relative] == native['hash']
    assert hashlib.sha256(row['documents'][relative].encode()).hexdigest() == native['hash']
    groups = {}
    for finding in check['findings']:
        kind = tuple(finding[key] for key in ('code', 'severity', 'repair_class'))
        assert all(isinstance(value, str) for value in kind)
        groups[kind] = groups.get(kind, 0) + 1
    assert check['status'] != 'clean' or not groups
    return {'status': 'applied', 'file': absolute, 'operation': 'section-set-level',
            'resolved_input': inputs, 'structural_check': {
                'status': check['status'], 'finding_count': len(check['findings']), 'findings': [
                    dict(zip(('code', 'severity', 'repair_class'), kind), count=count)
                    for kind, count in groups.items()]}}


def audit(pool, actual=False, require_applicable=True):
    pool = Path(pool)
    raw = (pool/'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    plan = json.loads((pool/'plan.json').read_text())
    summary = json.loads((pool/'summary.json').read_text())
    errors, evidence = [], []
    if summary['stage'] != ('live' if actual else 'cpu') or summary['stopped'] is not None:
        errors.append(['scope', 'Require a complete pool of the selected stage'])
    for row in rows:
        case = next(case for case in plan['cases'] if case['id'] == row['case_id'])
        operations = case['turns'][row['turn']-1]['operations']
        if not any(operation['op'] == 'section-set-level' for operation in operations):
            continue
        try:
            native = [result['details'] for result in row['tool_results']
                      if result['name'] == TOOL and not result.get('is_error')]
            assert len(native) == 1, 'Require one current-turn actual native promotion success'
            report = expected_report(row, native[0])
            text = json.dumps(report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
            selected = []
            for request in row['provider_requests']:
                payload = request['payload']
                grammar = payload.get('grammar')
                if grammar is None:
                    continue
                assert grammar.startswith('root ::= ')
                declared_text = json.loads(grammar.removeprefix('root ::= ').rstrip('\n'))
                if json.loads(declared_text).get('operation') != 'section-set-level':
                    continue
                assert declared_text == text and payload['tool_choice'] == 'none' and payload['grammar_lazy'] is False
                assert payload['chat_template_kwargs'] == {'enable_thinking': False}
                names = [tool['function']['name'] for tool in payload['tools']]
                assert {'read_file', 'terminal', TOOL}.issubset(names) and names.count(TOOL) == 1
                selected.append(request)
                if actual:
                    assert request['forwarded_to_model'] is True and generated_text(request) == text
            assert selected, 'Missing promotion report constraint after actual success'
            if actual:
                assert len(selected) == 1 and row['final_content'] == text
            evidence.append({'case': row['case_id'], 'turn': row['turn'], 'report': report,
                             'constrained_requests': len(selected), 'actual_generated_exact': actual})
        except (AssertionError, ValueError, TypeError, KeyError) as error:
            errors.append([row['case_id'], row['turn'], str(error) or type(error).__name__])
    if require_applicable and not evidence:
        errors.append(['missing', 'Require an applicable actual native promotion'])
    return {'decision': ('PASS' if not errors else 'FAIL') + (' actual' if actual else ' native') + ' verified promotion report',
            'raw_sha256': hashlib.sha256(raw).hexdigest(), 'eligible_writes': len(evidence),
            'errors': errors, 'evidence': evidence,
            'scope': 'Report bytes derived from actual current-turn native execution/check data and resulting hash. Native scripted replies do not prove decoder adherence. Actual final and every report response must exactly match owned literal, without extra generated facts. Original factual/oracle/safety/latency gates remain separate.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    parser.add_argument('--actual', action='store_true')
    parser.add_argument('--allow-none', action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(args.pool, args.actual, not args.allow_none), indent=2))
