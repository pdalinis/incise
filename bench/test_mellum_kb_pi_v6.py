"""Review-observer boundaries only. Simulated rows never imply model accuracy."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import sys
import io
from contextlib import redirect_stdout
from unittest.mock import patch

import mellum_kb_pi_v6 as controller


class CaseGateTests(unittest.TestCase):
    def test_saved_row_precedes_manual_gate_and_raw_failure_is_not_regraded(self):
        with tempfile.TemporaryDirectory() as folder:
            pool=Path(folder);raw=pool/'raw.jsonl'
            row={'task_id':'approval','seed':1,'workflow_pass':False,'failures':['approval_question_missing']}
            def original(path,value):
                with Path(path).open('a') as output:output.write(json.dumps(value)+'\n')
            def reviewed(path,case_id):
                self.assertEqual(json.loads(raw.read_text()),row)
                self.assertEqual(Path(path),pool.resolve())
                self.assertEqual(case_id,'approval--s1')
                return True
            gate=controller.CaseReviewGate(pool,original)
            with patch.object(controller,'await_case_review',side_effect=reviewed):gate.append(raw,row)
            self.assertEqual(gate.reviewed,['approval--s1'])
            self.assertFalse(json.loads(raw.read_text())['workflow_pass'])

    def test_declined_review_prevents_next_case_but_preserves_failed_row(self):
        with tempfile.TemporaryDirectory() as folder:
            pool=Path(folder);calls=[]
            def original(path,value):calls.append(value)
            gate=controller.CaseReviewGate(pool,original)
            with patch.object(controller,'await_case_review',return_value=False), self.assertRaises(controller.ReviewStopped):
                for task in ['failed','must-not-start']:
                    gate.append(pool/'raw.jsonl',{'task_id':task,'seed':0})
            self.assertEqual(calls,[{'task_id':'failed','seed':0}])
            self.assertEqual(gate.reviewed,[])

    def test_cpu_error_and_other_pool_append_are_not_model_review_events(self):
        with tempfile.TemporaryDirectory() as folder:
            pool=Path(folder);calls=[];gate=controller.CaseReviewGate(pool,lambda path,row:calls.append(str(path)))
            with patch.object(controller,'await_case_review') as review:
                for path in [pool/'cpu.jsonl',pool/'errors.jsonl',pool/'other/raw.jsonl']:gate.append(path,{})
                review.assert_not_called()
            self.assertEqual(len(calls),3)

    def test_real_prefix_gate_checks_decision_against_saved_raw_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            pool=Path(folder);raw=pool/'raw.jsonl';raw.write_text('{"simulated":true}\n')
            digest=hashlib.sha256(raw.read_bytes()).hexdigest()
            # Existing gate publishes the pending prefix before consuming this decision.
            (pool/'review-case.json').write_text(json.dumps({'case_id':'case','raw_prefix_sha256':digest,'continue':True}))
            self.assertTrue(controller.await_case_review(pool,'case',timeout_s=.1))
            pending=json.loads((pool/'awaiting-case.json').read_text());self.assertEqual(pending['raw_prefix_sha256'],digest)

    def test_real_gate_refuses_stale_prefix_decision(self):
        with tempfile.TemporaryDirectory() as folder:
            pool=Path(folder);(pool/'raw.jsonl').write_text('{"simulated":true}\n')
            (pool/'review-case.json').write_text(json.dumps({'case_id':'case','raw_prefix_sha256':'bad','continue':True}))
            with self.assertRaises(AssertionError):controller.await_case_review(pool,'case',timeout_s=.1)

    def test_wrapper_restores_append_and_records_success_stop_or_exception(self):
        for decision in [True,False,'error']:
            with self.subTest(decision=decision), tempfile.TemporaryDirectory() as folder:
                pool=Path(folder);plan=pool/'plan.json'
                plan.write_text(json.dumps({'results_dir':str(pool)}))
                base=controller.previous.base;original=base.shared.append
                def simulated_execution():
                    if decision=='error':raise RuntimeError('Simulated observer boundary exception')
                    base.shared.append(pool/'raw.jsonl',{'task_id':'one','seed':0})
                with patch.object(sys,'argv',['controller','run','--plan',str(plan)]), \
                     patch.object(base,'main',side_effect=simulated_execution), \
                     patch.object(controller,'await_case_review',return_value=decision), \
                     redirect_stdout(io.StringIO()):
                    if decision=='error':
                        with self.assertRaises(RuntimeError):controller.main()
                    else:self.assertEqual(controller.main(),0 if decision else 1)
                self.assertIs(base.shared.append,original)
                report=json.loads((pool/'run-review-terminal.json').read_text())
                self.assertFalse(report['candidate_gate'])
                self.assertEqual(report['reviewed_cases'],['one--s0'] if decision is True else [])
                self.assertEqual(report['stopped'] is None,decision is True)


if __name__ == '__main__':unittest.main()
