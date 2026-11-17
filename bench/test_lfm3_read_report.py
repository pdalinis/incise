import unittest
import lfm3_read_report as control

class ReadReportTests(unittest.TestCase):
    def test_population_is_six_read_tasks_at_three_new_seeds(self):
        self.assertEqual(len(control.load_tasks()), 6)
        self.assertEqual(len(control.SEEDS), 3)
        self.assertTrue(all(control.d.original.composition.task_family(t) == 'table-read' for t in control.load_tasks()))
    def test_host_menu_accepts_only_read_and_report_then_read(self):
        task = control.load_tasks()[0]
        p = {'model': control.d.original.MODEL_ID, 'seed': 1010, 'max_tokens': 8192,
             **control.sampling.settings('original'), 'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
             'tools': [{'function': {'name': n}} for n in ['read', 'report_table']]}
        self.assertEqual(control.verify_requests([p], task, 'host-report', 1010), [])
        p['tools'].append({'function': {'name': 'write'}})
        self.assertTrue(control.verify_requests([p], task, 'host-report', 1010))

if __name__ == '__main__': unittest.main()
