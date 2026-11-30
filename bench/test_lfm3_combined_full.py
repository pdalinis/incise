import copy
import unittest
from pathlib import Path
from types import SimpleNamespace
import lfm3_combined_full as control


class CombinedFullTests(unittest.TestCase):
    def setUp(self):
        self.targets = dict(control.TARGETS)
        self.tasks = control.load_tasks()
        control.TARGETS.update({t['id']: None for t in self.tasks})
        self.read = next(t for t in self.tasks if control.is_read(t))
        self.edit = next(t for t in self.tasks if not control.is_read(t))

    def tearDown(self):
        control.TARGETS.clear()
        control.TARGETS.update(self.targets)

    def payload(self, task, names):
        return {'model': control.d.original.MODEL_ID, 'seed': 1201, 'max_tokens': 8192,
                **control.sampling.settings('original'),
                'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
                'tools': [{'function': {'name': n}} for n in names]}

    def test_population_and_future_registration_allowlist(self):
        self.assertEqual(len(self.tasks), 48)
        self.assertEqual(sum(control.is_read(t) for t in self.tasks), 6)
        self.assertEqual(control.SEEDS, (1201,))
        control.TARGETS[self.edit['id']] = 'table_add_row_target'
        old = control.d.worker_request
        with control.collector():
            for condition in control.CONDITIONS:
                request = control.d.worker_request(SimpleNamespace(endpoint='http://localhost/v1'), Path('/tmp/probe'), self.read, condition, 1201)
                self.assertIn('table_add_row_target', request['tools'])
                self.assertIn('report_table', request['tools'])
            with control.d.original.trial_sandbox() as sandbox:
                self.assertEqual(sandbox, control.WORK / 'trial')
        self.assertIs(control.d.worker_request, old)

    def test_both_edit_arms_gate_only_resolved_routes(self):
        full = control.d.original.BASE_TOOLS + control.d.original.INCISE_TOOLS
        for condition in control.CONDITIONS:
            self.assertEqual(control.verify_requests([self.payload(self.edit, full)], self.edit, condition, 1201), [])
            control.TARGETS[self.edit['id']] = 'table_add_row_target'
            gated = self.payload(self.edit, ['read', 'table_add_row_target'])
            self.assertEqual(control.verify_requests([gated, self.payload(self.edit, ['read'])], self.edit, condition, 1201), [])
            self.assertTrue(control.verify_requests([self.payload(self.edit, full)], self.edit, condition, 1201))
            control.TARGETS[self.edit['id']] = None

    def test_only_read_treatment_gets_host_menu_and_capsule_guard(self):
        p = self.payload(self.read, ['read', 'report_table'])
        self.assertEqual(control.verify_requests([p, self.payload(self.read, ['read'])], self.read, 'combined', 1201), [])
        self.assertTrue(control.verify_requests([p], self.read, 'current-gated', 1201))
        control_menu = control.d.original.BASE_TOOLS + control.d.original.INCISE_TOOLS + ['report_table']
        self.assertEqual(control.verify_requests([self.payload(self.read, control_menu)], self.read, 'current-gated', 1201), [])
        self.assertTrue(control.verify_requests([self.payload(self.read, control_menu)], self.read, 'combined', 1201))
        manifest = {'capsules': {control.capsule_key(self.read['id'], 'combined'): {'first_request': copy.deepcopy(p)}}}
        p['messages'][0]['content'] += ' changed'
        self.assertTrue(control.verify_requests([p], self.read, 'combined', 1201, manifest))

    def test_paired_summary_preserves_task_seed_identity(self):
        rows = {}
        for task in (self.edit, self.read):
            for condition in control.CONDITIONS:
                grade = {'outcome': 'correct' if condition == 'combined' or not control.is_read(task) else 'wrong', 'harmful': False, 'destructive': False}
                rows[task['id'], 1201, condition] = {'task_id': task['id'], 'seed': 1201, 'condition': condition, 'execution_status': 'completed',
                    'checkpoints': {'8': {'strict': grade, 'audit': grade, 'elapsed_s': 1, 'completion_tokens': 2, 'actual_requests': 1}}}
        result = control.summarize(rows)
        self.assertEqual(result['expected_sessions'], 96)
        self.assertEqual(result['cells']['audit']['combined']['correct'], 2)
        self.assertEqual(result['by_family']['audit']['table-read']['current-gated']['correct'], 0)
        self.assertEqual(result['by_seed']['audit']['1201']['current-gated']['n'], 2)

if __name__ == '__main__':
    unittest.main()
