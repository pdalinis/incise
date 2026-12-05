"""Receipt forgery controls against a retained real scripted-SDK termination.

No model calls; the fixture is the previous failed harness's actual provider and CLI logs.
"""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from mellum_native_receipt_v3 import native_receipt


class ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pool=Path('bench/results/mellum_intent_native_protocol_v1_20261204')
        name='intent-clear-delete-refused'
        raw=next(s for s in (pool/(name+'-stdout.log')).read_text().splitlines() if s.startswith('PI_BENCH_RESULT='))
        cls.row=json.loads(raw.split('=',1)[1])
        document=Path('bench/synthetic/mellum-kb-independent10-v1-20261204/library.md').read_text()
        digest=hashlib.sha256(document.encode()).hexdigest()
        cls.row.update(initial_sha256=digest,final_sha256=digest,final_document=document,
                       host_inspections=list(map(json.loads,(pool/(name+'-cli.jsonl')).read_text().splitlines())))

    def test_genuine_sdk_and_cli_evidence(self):
        self.assertEqual(native_receipt(self.row)['policy_route'],'intent-clarification')

    def test_evidence_mutations_declined(self):
        mutations=[lambda r:r.update(capped=True),lambda r:r.update(host_inspections=[]),
                   lambda r:r.update(final_document=r['final_document']+'\n'),
                   lambda r:r['tool_execution_events'][-1]['result'].update(terminate=False),
                   lambda r:r['tool_execution_events'][-1].update(provider_request_count=999),
                   lambda r:r['tool_results'][0].update(content='Done.'),
                   lambda r:r['tool_results'][0]['details'].update(changed=True),
                   lambda r:r['tool_results'][0]['details'].update(mutationExecuted=True)]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                row=copy.deepcopy(self.row);mutation(row);self.assertIsNone(native_receipt(row))

    def test_consistent_but_unbacked_targets_declined(self):
        for heading,item in [('Missing','Label folder'),('Field library > Loan checklist','Invented')]:
            row=copy.deepcopy(self.row)
            for details in [row['tool_results'][0]['details'],row['tool_execution_events'][-1]['result']['details']]:
                details['target'].update(heading=heading,item=item)
            self.assertIsNone(native_receipt(row))

if __name__=='__main__':unittest.main()
