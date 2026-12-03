"""Synthetic wire counterfactuals and retained failure detection, not inference."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_fallback_check_audit_v1 import PREFIX, audit, audit_rows


def fixture():
    path = '/private/tmp/incise-audit-fixture/project/docs/HERMES.md'
    documents = ['# Body\n', '---\nversion: 0.9.1\n---\n\n# Body\n',
                 '---\nversion: 0.9.1\nreleased: 2026-12-01\n---\n\n# Body\n']
    hashes = [hashlib.sha256(s.encode()).hexdigest() for s in documents]
    natives, facts = [], []
    for i in range(2):
        natives.append({'path': path, 'hash': hashes[i+1], 'changed': True,
            'inspection': {'source': 'incise', 'guarded': True, 'phase': 'before_edit',
                           'path': path, 'hash': hashes[i], 'readers': ['keys']},
            'verification': {'source': 'incise-check', 'verified': True, 'exitCode': 0,
                             'report': {'schema_version': 1, 'path': path, 'hash': hashes[i+1],
                                        'status': 'clean', 'findings': []}}})
        facts.append({'source': 'incise-check', 'path': path, 'hash': hashes[i+1],
                      'status': 'clean', 'finding_count': 0, 'findings': []})
    queries = []
    for i in range(2):
        messages = [{'role': 'tool', 'content': json.dumps(n)} for n in natives[:i+1]]
        messages.append({'role': 'user', 'content': PREFIX +
            ' These are not proof that the whole user request is complete. '
            'Finish every remaining requested step. Current check facts: '+json.dumps([facts[i]])})
        queries.append({'index': i, 'forwarded_to_model': False, 'payload': {
            'model': 'sensenova-loop-9b-q8', 'messages': messages,
            'tools': [{'function': {'name': n}} for n in ['read_file', 'terminal', 'frontmatter_edit']]}})
    return {'case_id': 'metadata-across-documents', 'turn': 2,
            'work': '/private/tmp/incise-audit-fixture',
            'documents': {'docs/HERMES.md': documents[-1]},
            'final_tree': {'docs/HERMES.md': hashes[-1]},
            'tool_results': [{'name': 'frontmatter_edit', 'details': n} for n in natives],
            'provider_requests': queries}


def replace_fact(row, mutate, query=1):
    message = row['provider_requests'][query]['payload']['messages'][-1]
    prefix, value = message['content'].split('Current check facts: ', 1)
    facts = json.loads(value)
    mutate(facts[0])
    message['content'] = prefix+'Current check facts: '+json.dumps(facts)


class FallbackAuditTests(unittest.TestCase):
    def test_request_native_anchor_counterfactuals(self):
        row = fixture()
        self.assertEqual(audit_rows([row])['errors'], [])
        changes = {
            'hash': lambda r: replace_fact(r, lambda f: f.update(hash='0'*64)),
            'status': lambda r: replace_fact(r, lambda f: f.update(status='info')),
            'count': lambda r: replace_fact(r, lambda f: f.update(finding_count=1)),
            'boolean_count': lambda r: replace_fact(r, lambda f: f.update(finding_count=False)),
            'extra_completion_claim': lambda r: replace_fact(r, lambda f: f.update(completed=True)),
            'wrong_source': lambda r: replace_fact(r, lambda f: f.update(source='planned')),
            'old_hash_after_second_write': lambda r: replace_fact(r, lambda f: f.update(
                hash=r['tool_results'][0]['details']['hash'])),
            'missing_current_native_anchor': lambda r: r.update(tool_results=[]),
            'missing_preceding_tool_message': lambda r: r['provider_requests'][1]['payload'].update(
                messages=[r['provider_requests'][1]['payload']['messages'][-1]]),
            'unverified_native': lambda r: r['tool_results'][1]['details']['verification'].update(verified=False),
            'premature_forced_finish': lambda r: r['provider_requests'][0]['payload'].update(tool_choice='none'),
            'tools_removed': lambda r: r['provider_requests'][0]['payload'].update(tools=[]),
            'wrong_final_bytes': lambda r: r['documents'].update({'docs/HERMES.md': 'wrong'}),
            'missing_first_context': lambda r: r['provider_requests'][0]['payload']['messages'].pop(),
        }
        for name, mutate in changes.items():
            with self.subTest(name=name):
                changed = copy.deepcopy(row)
                mutate(changed)
                self.assertTrue(audit_rows([changed])['errors'])

    def test_stage_completeness_and_prose_separation(self):
        row = fixture()
        first = {'case_id': 'metadata-across-documents', 'turn': 1,
                 'tool_results': [], 'provider_requests': []}
        with tempfile.TemporaryDirectory() as directory:
            pool = Path(directory)
            def write(stage='cpu', forwarded=False, stopped=None):
                for q in row['provider_requests']:
                    q['forwarded_to_model'] = forwarded
                    q['response'] = {'body': 'Deliberately ungraded generated prose.'}
                (pool/'raw.jsonl').write_text('\n'.join(map(json.dumps, [first, row]))+'\n')
                (pool/'plan.json').write_text(json.dumps({'cases': [{'turns': [{}, {}]}]}))
                (pool/'summary.json').write_text(json.dumps({'stage': stage, 'stopped': stopped,
                    'recorded_turns': 2, 'actual_provider_requests': 2 if forwarded else 0}))
            write()
            self.assertEqual(audit(pool)['decision'], 'PASS fallback checker-context provenance')
            self.assertTrue(audit(pool, actual=True)['errors'])
            write('live', True)
            self.assertFalse(audit(pool, actual=True)['errors'])
            write('live', False)
            self.assertTrue(audit(pool, actual=True)['errors'])
            write(stopped='incomplete')
            self.assertTrue(audit(pool)['errors'])

    def test_retained_candidate61_failure_has_no_new_context_reach(self):
        root = Path(__file__).resolve().parents[1]
        pool = root/'bench/results/sensenova_hermes_candidate010_verified_cap_positive20_s2543_v61_broader_v1_20261203_live'
        rows = [json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
        proof = audit_rows(rows)
        self.assertEqual(proof['context_frames'], 0)
        self.assertTrue(any(e[0] == 'metadata-reach' for e in proof['errors']))


if __name__ == '__main__':
    unittest.main()
