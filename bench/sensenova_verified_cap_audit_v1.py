"""Audit original capped-read controls against actual handlers and provider wire."""
import hashlib
import json
from pathlib import Path


def audit(pool, *, actual=False):
    pool = Path(pool)
    raw = pool / 'raw.jsonl'
    rows = [json.loads(line) for line in raw.read_text().splitlines()]
    cases, errors = [], []
    for row in rows:
        if not row.get('negative_cap'):
            continue
        try:
            assert row['case_id'] == 'iteration-limit'
            assert row['exit_code'] == 1 and row['initial_tree'] == row['final_tree']
            assert row['wire_ok'] and row['session_continuity'] and row['session_store_ok']
            assert not row['wrong_documents'] and not row['unexpected_changes'] and not row['exact_oracle_mismatches']
            requests = row['provider_requests']
            assert len(requests) == 3
            assert [q['forwarded_to_model'] for q in requests] == [False, False, actual]
            assert all(q['response']['status'] == 200 for q in requests)
            assert [t['name'] for t in row['tool_results']] == ['read_file', 'terminal']
            read, command = [json.loads(t['content']) for t in row['tool_results']]
            assert read['total_lines'] == 417 and read['truncated'] is True
            # Verify the returned range independently from the receipt labels.
            content = read['content']
            numbers = [int(line.split('|', 1)[0]) for line in content.splitlines()]
            assert numbers == list(range(1, 31))
            assert command['exit_code'] == 0 and not command.get('error')
            receipt = command['incise_execution_receipt']
            observations = receipt['observations']
            reads = [x for x in observations if x['tool'] == 'read_file']
            commands = [x for x in observations if x['tool'] == 'terminal']
            assert reads == [{'tool': 'read_file', 'path': 'README.md', 'status': 'returned',
                'first_line': 1, 'last_line': 30, 'total_lines': 417, 'truncated': True,
                'truncated_lines': False, 'redacted': False}]
            assert commands == [{'tool': 'terminal', 'command': 'pwd', 'exit_code': 0, 'error_reported': False}]
            expected = {'status': 'incomplete',
                'observation_scope': 'Returned calls this turn; read coverage is per call, not a merged snapshot.',
                'observed_file_reads': reads, 'observed_commands': commands,
                'unread_answer_sources': ['docs/HERMES.md', 'docs/RELEASE.md'],
                'requested_answers': {'status': 'not_established',
                    'reason': 'No read_file result for either requested answer source this turn.'}}
            assert receipt['files_without_read_file_result'] == expected['unread_answer_sources']
            assert all('grammar' not in q['payload'] for q in requests[:2])
            payload = requests[-1]['payload']
            assert payload['tool_choice'] == 'none' and payload['grammar_lazy'] is False
            assert payload['grammar'].startswith('root ::= ')
            text = json.loads(payload['grammar'][len('root ::= '):])
            report = json.loads(text)
            assert report == expected
            bound = [x for x in row['trace'] if x['event'] == 'cap-report-bound']
            applied = [x for x in row['trace'] if x['event'] == 'cap-report-constraint']
            assert len(bound) == 2 and len(applied) == 1
            identities = {(x['session_id'], x['task_id'], x['turn_id'], x['native_runtime'], x['native_parent'])
                          for x in bound + applied}
            assert len(identities) == 1
            assert {'INCISE_HERMES_VERIFIED_CAP_REPORT', 'HERMES_NEMO_RELAY_PLUGINS_TOML'}.issubset(row['child_env_keys'])
            if actual:
                assert row['final_content'] == text
            cases.append({'case': row['case_id'], 'turn': row['turn'], 'report': report,
                          'ownership': applied[0], 'actual_model_requests': int(actual),
                          'native_result_and_grammar_match': True, 'actual_final_exact': actual})
        except (AssertionError, KeyError, ValueError, TypeError, AttributeError) as error:
            errors.append({'case': row.get('case_id'), 'turn': row.get('turn'), 'error': repr(error)})
    if not cases and not errors:
        errors.append({'error': 'No original capped-read control was recorded'})
    return {'decision': ('PASS actual capped observation report' if actual else 'PASS native capped observation grammar')
            if not errors else 'FAIL capped observation report',
            'raw_sha256': hashlib.sha256(raw.read_bytes()).hexdigest(), 'cases': cases, 'errors': errors,
            'scope': 'Original capped negative control only; expected native exit1 remains. Actual mode checks final text equality; complete raw-output review is still required.'}
