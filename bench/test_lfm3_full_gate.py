import unittest
from types import SimpleNamespace
from pathlib import Path
import lfm3_full_gate as control


class FullGateTests(unittest.TestCase):
    def setUp(self):
        self.targets = dict(control.TARGETS)

    def tearDown(self):
        control.TARGETS.clear()
        control.TARGETS.update(self.targets)

    def test_full_population_and_read_report_tool_are_retained(self):
        tasks = control.load_tasks()
        self.assertEqual(len(tasks), 48)
        task = next(t for t in tasks if control.d.original.composition.task_family(t) == 'table-read')
        control.TARGETS.update({t['id']: None for t in tasks})
        old = control.d.original.trial_sandbox
        with control.collector():
            request = control.d.worker_request(SimpleNamespace(endpoint='http://localhost/v1'), Path('/tmp/probe'),
                                              task, 'routed-no-native-writes', 912)
            self.assertIn('report_table', request['tools'])
            self.assertIn('edit', request['tools'])
            with control.d.original.trial_sandbox() as sandbox:
                self.assertEqual(sandbox, control.WORK / 'trial')
        self.assertIs(control.d.original.trial_sandbox, old)

    def payload(self, task, names):
        return {'model': control.d.original.MODEL_ID, 'seed': 912, 'max_tokens': 8192,
                **control.sampling.settings('original'),
                'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
                'tools': [{'function': {'name': n}} for n in names]}

    def test_fallback_keeps_native_writes_but_routed_gate_does_not(self):
        task = control.load_tasks()[0]
        control.TARGETS[task['id']] = None
        names = control.d.original.BASE_TOOLS + control.d.original.INCISE_TOOLS
        p = self.payload(task, names)
        self.assertEqual(control.verify_requests([p], task, 'routed-no-native-writes', 912), [])
        control.TARGETS[task['id']] = 'table_add_row_target'
        p = self.payload(task, ['read', 'table_add_row_target'])
        self.assertEqual(control.verify_requests([p], task, 'routed-no-native-writes', 912), [])
        p['tools'].append({'function': {'name': 'write'}})
        self.assertTrue(control.verify_requests([p], task, 'routed-no-native-writes', 912))

    def test_read_fallback_requires_the_report_tool(self):
        task = next(t for t in control.load_tasks() if control.d.original.composition.task_family(t) == 'table-read')
        control.TARGETS[task['id']] = None
        names = control.d.original.BASE_TOOLS + control.d.original.INCISE_TOOLS + ['report_table']
        self.assertEqual(control.verify_requests([self.payload(task, names)], task, 'routed-no-native-writes', 912), [])
        self.assertTrue(control.verify_requests([self.payload(task, names[:-1])], task, 'routed-no-native-writes', 912))


if __name__ == '__main__':
    unittest.main()
