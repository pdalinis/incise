"""Fault injection against the full Hermes qualification wire auditor."""
import copy
import json
import os
import unittest

from sensenova_hermes_qualify_audit_v1 import ROOT, audit_row


class HermesWireAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / 'bench/sensenova_loop_9b_q8_hermes_qualify_s149_v1_20261130_plan.json').read_text())
        # Unit tests use the locally built CLI for read-only baseline checks.
        # The actual qualification plans keep their immutable binary pins.
        cls.plan['binary'] = os.environ.get('INCISE_BIN', str(ROOT / 'target/debug/incise'))
        pool = ROOT / cls.plan['results']['cpu']
        cls.row = json.loads((pool / 'raw.jsonl').read_text().splitlines()[0])

    def test_recorded_positive(self):
        self.assertTrue(audit_row(self.plan, self.row, 'cpu')['no_retry_or_interface_fault'])

    def test_faults_are_rejected(self):
        def request(row):
            return row['raw']['provider_requests'][0]

        def extra_request(row):
            row['raw']['provider_requests'].append(copy.deepcopy(row['raw']['provider_requests'][-1]))

        def hidden_extra_call(row):
            messages = row['raw']['provider_requests'][1]['payload']['messages']
            item = next(m for m in messages if m.get('tool_calls'))
            item['tool_calls'].append(copy.deepcopy(item['tool_calls'][0]))

        faults = {
            'provider retry': extra_request,
            'changed seed': lambda r: request(r)['payload'].update(seed=999),
            'native reasoning effort': lambda r: request(r)['payload'].update(reasoning_effort='none'),
            'changed sampler': lambda r: request(r)['payload'].update(temperature=0.7),
            'wrong menu': lambda r: request(r)['payload']['tools'].pop(),
            'HTTP error': lambda r: request(r)['response'].update(status=503),
            'incomplete SSE': lambda r: request(r)['response'].update(body=request(r)['response']['body'].replace('data: [DONE]', '')),
            'hidden extra native call': hidden_extra_call,
            'foreign path': lambda r: r['raw']['tool_results'][0]['details'].update(path='/private/tmp/elsewhere/' + r['raw']['task_id']),
            'wrong file with same suffix': lambda r: r['raw']['tool_results'][0]['details'].update(path='/private/tmp/elsewhere/corpus/tables/aligned.md'),
            'new file': lambda r: r['raw']['final_tree'].update(unexpected='0' * 64),
            'changed runtime': lambda r: r['raw']['runtime_after'].update(props_sha256='0' * 64),
            'invented visible reply': lambda r: r['raw']['events'].append({'type': 'text', 'text': 'Invented completion.'}),
            'new checker finding': lambda r: r['check']['findings'].append({'code': 'invented', 'message': 'new'}),
            'saved assistant prefix': lambda r: request(r)['payload']['messages'].append({'role': 'assistant', 'content': 'Earlier trial'}),
        }
        for name, mutate in faults.items():
            with self.subTest(name=name):
                row = copy.deepcopy(self.row)
                mutate(row)
                with self.assertRaises((AssertionError, KeyError, ValueError)):
                    audit_row(self.plan, row, 'cpu')


if __name__ == '__main__':
    unittest.main()
