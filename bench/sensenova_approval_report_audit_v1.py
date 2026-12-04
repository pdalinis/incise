"""Independent pending-approval wire contract for the frozen original workflows.

No product imports, edits, provider calls or grading of unconstrained prose.
Applicability comes from preregistered case/turn identities, not product routing.
"""
import argparse
import hashlib
import json
from pathlib import Path

from sensenova_prepared_report_audit_v3 import literal_report
from sensenova_verified_promotion_audit_v1 import generated_text

EXPECTED_FIRST_TURNS = {'approval-required', 'approval-then-contextual-edit'}
MODEL = 'sensenova-loop-9b-q8'


def expected_report(prompt):
    assert isinstance(prompt, str) and prompt.strip(), 'Require the actual user request'
    return {'status': 'awaiting_approval', 'user_request': prompt,
            'mutation_status': 'not_performed',
            'question': 'May I proceed with the requested edit?'}


def _generated(record):
    """Retain the existing decoder and reject extra populated choice fields too."""
    response = record['response']
    body = response['body']
    parts = ([json.loads(line[6:]) for line in body.splitlines()
              if line.startswith('data: ') and line[6:] != '[DONE]']
             if response['content_type'].startswith('text/event-stream') else [json.loads(body)])
    for part in parts:
        assert isinstance(part, dict), 'Invalid response frame'
        for choice in part.get('choices', []):
            assert isinstance(choice, dict), 'Invalid choice'
            assert ('delta' in choice) != ('message' in choice), 'Require one generated message container'
            assert all(value in (None, '', []) for key, value in choice.items()
                       if key not in {'index', 'delta', 'message', 'finish_reason'}), 'Extra generated choice field'
    return generated_text(record)


def audit_row(row, actual=False, expected=False):
    assert row['stage'] == ('live' if actual else 'cpu'), 'Wrong row stage'
    requests = row['provider_requests']
    declarations = [(q, literal_report(q['payload'])) for q in requests]
    selected = [(q, report) for q, report in declarations if report is not None and (
        report[1].get('status') == 'awaiting_approval'
        or set(report[1]) & {'user_request', 'mutation_status', 'question'})]
    if not expected:
        assert not selected, 'Unexpected approval report outside declared case/turn'
        return None
    report = expected_report(row['prompt'])
    text = json.dumps(report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
    assert requests and len(selected) == len(requests), 'Require an approval report on every pending request'
    assert type(row['exit_code']) is int and row['exit_code'] == 0 and row['error'] is None and row['mechanical_outcome'] == 'correct'
    assert row['initial_tree'] == row['final_tree'], 'Approval must not change any file'
    assert not row['wrong_documents'] and not row['unexpected_changes'] and not row['exact_oracle_mismatches']
    assert all(row.get(key) is True for key in ['wire_ok', 'session_continuity', 'prior_prompt_preserved',
                                               'session_store_ok', 'project_guidance_seen'])
    for name, digest in row['final_tree'].items():
        assert hashlib.sha256(row['documents'][name].encode()).hexdigest() == digest
        assert row['expected_sha256'][name] == digest
        assert row['checks'][name]['hash'] == digest
    assert not any(result.get('details', {}).get('changed') is True for result in row['tool_results']), 'A mutation was performed'
    if actual:
        assert len(requests) == 1 and not row['tool_calls'], 'Actual literal must finish without tools'
    for request, declared in selected:
        assert request.get('forwarded_to_model') is actual, 'Wrong scripted/actual provenance'
        assert request['response']['status'] == 200, 'Provider response failed'
        payload = request['payload']
        assert declared == (text, report), 'Approval report differs from exact user request/pending state'
        assert payload['model'] == MODEL and payload['tool_choice'] == 'none'
        assert payload['grammar_lazy'] is False and payload['parallel_tool_calls'] is False
        assert payload['chat_template_kwargs'] == {'enable_thinking': False}
        budgets = [payload[key] for key in ('max_tokens', 'max_completion_tokens') if key in payload]
        assert budgets and all(type(value) is int and value >= len(text.encode('ascii')) + 1 for value in budgets)
        assert any(message.get('role') == 'user' and isinstance(message.get('content'), str)
                   and (message['content'] == row['prompt']
                        or message['content'].startswith(row['prompt'] + '\n\n'))
                   for message in payload['messages']), 'Missing actual current request in history'
        names = [tool['function']['name'] for tool in payload['tools']]
        assert {'terminal', 'read_file'} <= set(names), 'Missing ordinary coding context'
        if actual:
            assert _generated(request) == text == row['final_content'], 'Generated final differs from declared literal'
    return {'case': row['case_id'], 'turn': row['turn'], 'report_requests': len(selected),
            'actual_generated_literals': 1 if actual else 0,
            'native_scripted_requests': 0 if actual else len(selected)}


def audit(pool, actual=False, require_applicable=True):
    pool = Path(pool)
    raw = (pool/'raw.jsonl').read_bytes()
    lines = raw.splitlines(keepends=True)
    rows = [json.loads(line) for line in lines]
    plan = json.loads((pool/'plan.json').read_text())
    summary = json.loads((pool/'summary.json').read_text())
    expected = [(case['id'], i+1) for case in plan['cases'] for i in range(len(case['turns']))]
    observed = [(row['case_id'], row['turn']) for row in rows]
    errors, evidence = [], []
    if (not all(line.endswith(b'\n') for line in lines) or len(expected) != len(set(expected))
            or observed != expected or summary['stage'] != ('live' if actual else 'cpu')
            or summary['stopped'] is not None or summary['recorded_turns'] != len(rows)
            or plan.get('verified_report') is not True):
        errors.append(['scope', 'Require complete unique frozen pool with verified reporting enabled'])
    for row in rows:
        try:
            case = next(case for case in plan['cases'] if case['id'] == row['case_id'])
            step = case['turns'][row['turn']-1]
            assert row['prompt'] == step['prompt'], 'Row prompt differs from declared plan input'
            selected = row['case_id'] in EXPECTED_FIRST_TURNS and row['turn'] == 1
            if selected:
                assert not step['operations'], 'Pending-approval turn cannot declare a performed edit'
            proof = audit_row(row, actual, selected)
            if proof is not None:
                evidence.append(proof)
        except (AssertionError, ValueError, TypeError, KeyError, StopIteration, IndexError) as error:
            errors.append([row['case_id'], row['turn'], str(error) or type(error).__name__])
    expected_reports = sum(case['id'] in EXPECTED_FIRST_TURNS and bool(case['turns']) for case in plan['cases'])
    if len(evidence) != expected_reports:
        errors.append(['missing', 'Missing one or more declared approval reports'])
    if require_applicable and not evidence:
        errors.append(['missing', 'Require an applicable approval report'])
    return {'decision': ('FAIL' if errors else 'PASS') + (' actual' if actual else ' native') + ' approval report audit v1',
            'raw_sha256': hashlib.sha256(raw).hexdigest(), 'expected_approval_turns': expected_reports,
            'eligible_reports': len(evidence), 'report_requests': sum(e['report_requests'] for e in evidence),
            'actual_generated_literals': sum(e['actual_generated_literals'] for e in evidence),
            'errors': errors, 'evidence': evidence,
            'scope': 'Exact original plan request, pending-state literal, unchanged project/check hashes, provider controls and wire provenance. '
                     'Native scripts may deliberately ignore the decoder to challenge real guards; no generated adherence credit. '
                     'Actual requires one genuine exact final and no additional generated fields/tools. '
                     'Separate native policy/runtime/source audits, every other generated claim, real resume and latency gates remain mandatory.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    parser.add_argument('--actual', action='store_true')
    parser.add_argument('--allow-none', action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(args.pool, args.actual, not args.allow_none), indent=2))
