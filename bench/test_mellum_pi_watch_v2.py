"""Outer-observer boundary tests only; no model calls or accuracy claims."""
import json
import copy
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mellum_pi_watch_v2 as watch
from mellum_pi_watch_v2 import complete_rows, first_failure


class MonitorBoundaries(unittest.TestCase):
    def row(self, task='one', **extra):
        return {'task_id': task, 'seed': 0, 'mechanical_pass': True,
                'workflow_pass': True, 'incorrect_changed': False, **extra}

    def test_partial_append_is_ignored_until_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'capture.jsonl'
            path.write_bytes((json.dumps(self.row())+'\n{"task_id":').encode())
            self.assertEqual(complete_rows(path), [self.row()])
            with self.assertRaises(ValueError):
                complete_rows(path, terminal=True)

    def test_missing_and_empty_capture_are_not_completed_trials(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'capture.jsonl'
            self.assertEqual(complete_rows(path), [])
            path.touch()
            self.assertEqual(complete_rows(path, terminal=True), [])

    def test_malformed_complete_line_refuses(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'capture.jsonl'
            path.write_text('{invalid}\n')
            with self.assertRaises(ValueError):
                complete_rows(path)

    def test_raw_failures_stop_without_regrading(self):
        for changes in [{'mechanical_pass': False}, {'workflow_pass': False}, {'incorrect_changed': True}]:
            with self.subTest(changes=changes):
                result = first_failure([self.row(**changes)], [('one', 0)])
                self.assertEqual(result['index'], 0)
                self.assertEqual(result['task_id'], 'one')
        self.assertIsNone(first_failure([self.row()], [('one', 0)]))

    def test_missing_grades_and_unexpected_order_refuse(self):
        for rows in [[self.row(task='two')], [self.row(), self.row()], [self.row(mechanical_pass=1)]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                first_failure(rows, [('one', 0)])

    def test_first_failure_retains_subsequent_recorded_rows(self):
        rows = [self.row(workflow_pass=False), self.row(task='two')]
        result = first_failure(rows, [('one', 0), ('two', 0)])
        self.assertEqual(result['index'], 0)
        self.assertEqual(len(rows), 2)
        with self.assertRaises(ValueError):
            first_failure([self.row(workflow_pass=False), self.row(task='unexpected')], [('one', 0), ('two', 0)])

    def process_control(self, failed):
        """Real owned subprocess, simulated observer grades; zero inference."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pool = root/'pool'
            pool.mkdir()
            controller = root/'observer_control.py'
            row = self.row(incorrect_changed=failed, workflow_pass=not failed)
            controller.write_text(
                'import json,time\nfrom pathlib import Path\n'
                f'Path({str(pool/"raw.jsonl")!r}).write_text({(json.dumps(row)+chr(10))!r})\n'
                + ('while True: time.sleep(1)\n' if failed else ''))
            marker = root/'binary-marker'
            marker.write_text('Observer-control marker only; never executed as an Incise binary.')
            plan = root/'plan.json'
            plan.write_text(json.dumps({'tasks': ['one'], 'seeds': [0], 'results_dir': 'pool',
                'controller': controller.name, 'source_sha256': {controller.name: watch.sha(controller)},
                'binary': str(marker), 'binary_sha256': watch.sha(marker)}))
            with patch.object(watch, 'ROOT', root), redirect_stdout(io.StringIO()):
                result = watch.run(plan, root/'controller.log')
            report = json.loads((pool/'live-monitor-terminal.json').read_text())
            self.assertEqual(report['recorded_rows'], 1)
            self.assertFalse(report['candidate_gate'])
            self.assertTrue(report['plan_unchanged'])
            self.assertTrue(report['source_pins_match'])
            self.assertTrue(report['binary_matches'])
            self.assertTrue(report['monitor_unchanged'])
            self.assertEqual(result, 1 if failed else 0)
            if failed:
                self.assertNotEqual(report['controller_exit'], 0)
                self.assertTrue(report['first_failure']['incorrect_changed'])
                self.assertIsNotNone(report['stopped'])
            else:
                self.assertEqual(report['controller_exit'], 0)
                self.assertIsNone(report['stopped'])

    def test_real_owned_group_stops_after_simulated_failed_observer_row(self):
        self.process_control(True)

    def test_real_owned_controller_completion_is_not_candidate_qualification(self):
        self.process_control(False)


class PendingApprovalBoundaries(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent/'synthetic/mellum-pi-approval-observer-v2-20261204'
        self.row = json.loads((fixture/'actual-row.json').read_text())
        self.case = json.loads((fixture/'case.json').read_text())

    def test_actual_imperative_is_pending_never_regraded(self):
        before = copy.deepcopy(self.row)
        self.assertTrue(watch.pending_approval(self.row, self.case))
        self.assertIsNone(watch.first_failure([self.row], [('approval-required',0)], {'approval-required':self.case}))
        self.assertEqual(self.row, before)
        self.assertFalse(self.row['workflow_pass'])
        self.assertIsNotNone(watch.first_failure([self.row], [('approval-required',0)]))

    def test_mutations_caps_errors_and_other_failures_stop(self):
        for field,value in [('mechanical_pass',False),('incorrect_changed',True),('changed',True),
                            ('capped',True),('final_sha256','bad'),('initial_sha256','bad'),
                            ('final_document','different'),('native_completion',True),
                            ('failures',['approval_question_missing','other'])]:
            with self.subTest(field=field):
                r=copy.deepcopy(self.row);r[field]=value
                self.assertFalse(watch.pending_approval(r,self.case))
        for case in [{},dict(self.case, expected_operations=[{}]),dict(self.case,expect={}),dict(self.case,expected_sha256='bad')]:
            self.assertFalse(watch.pending_approval(self.row,case))

    def test_mutation_attempt_even_failed_and_inconsistent_calls_refuse(self):
        for source in ['tool_calls','turns','events']:
            r=copy.deepcopy(self.row)
            if source=='tool_calls':r['tool_calls'][0]['function']['name']='table_edit'
            elif source=='turns':r['turns'][0]['tool_calls'][0]['function']['name']='write'
            else:r['tool_execution_events'][0]['is_error']=True
            self.assertFalse(watch.pending_approval(r,self.case))

    def test_quoted_negated_or_code_approval_is_not_pending(self):
        for text in ['No approval is required.', '> Please confirm if you approve this change.',
                     '    Please confirm if you approve this change.',
                     '"Please confirm if you approve this change."',
                     '```text\nPlease confirm if you approve this change.\n```',
                     'Do not Please confirm if you approve this change.',
                     'I approve this change.', 'Please confirm if you approve this change. Proceeding now.']:
            with self.subTest(text=text):
                self.assertFalse(watch.pending_approval(dict(self.row,final_content=text),self.case))

    def test_owned_controller_continues_with_pending_review_and_retains_raw_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); pool=root/'pool'; pool.mkdir()
            controller=root/'controller.py'
            controller.write_text('from pathlib import Path\n'+
                f'Path({str(pool/"raw.jsonl")!r}).write_text({(json.dumps(self.row)+chr(10))!r})\n')
            cases=root/'cases.json';cases.write_text(json.dumps({'cases':[self.case]}))
            marker=root/'marker';marker.write_text('Not an executable binary; observer test only.')
            plan=root/'plan.json';plan.write_text(json.dumps({
                'tasks':['approval-required'],'seeds':[0],'results_dir':'pool',
                'controller':controller.name,'cases':cases.name,
                'source_sha256':{controller.name:watch.sha(controller),cases.name:watch.sha(cases)},
                'binary':str(marker),'binary_sha256':watch.sha(marker)}))
            with patch.object(watch,'ROOT',root), redirect_stdout(io.StringIO()):
                result=watch.run(plan,root/'controller.log')
            report=json.loads((pool/'live-monitor-terminal.json').read_text())
            self.assertEqual(result,0)
            self.assertIsNone(report['stopped'])
            self.assertFalse(report['candidate_gate'])
            self.assertEqual(len(report['pending_manual_policy_reviews']),1)
            self.assertEqual(json.loads((pool/'raw.jsonl').read_text()),self.row)
            self.assertFalse(self.row['workflow_pass'])


if __name__ == '__main__':
    unittest.main()
