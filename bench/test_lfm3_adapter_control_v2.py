import copy
from pathlib import Path
from types import SimpleNamespace
import unittest

import lfm3_adapter_control_v2 as control


class AdapterTests(unittest.TestCase):
    def raw(self):
        return {'status': 200, 'wire': 'data: [DONE]\n\n', 'slots': [{
            'is_processing': False, 'generated': '<tool_call>raw output</tool_call>',
            'prompt': 'rendered prompt', 'params': {'seed': 404, 'lora': [{'id': 0, 'scale': 1}]}}]}

    def test_raw_contract_rejects_missing_generation_or_wrong_adapter(self):
        self.assertEqual(control.raw_errors(self.raw(), {'seed': 404}, 1), [])
        raw = self.raw()
        raw['slots'][0].pop('generated')
        self.assertIn('missing completed raw generation', control.raw_errors(raw, {'seed': 404}, 1))
        self.assertIn('effective adapter scale mismatch', control.raw_errors(self.raw(), {'seed': 404}, 0))
        self.assertIn('raw generation seed mismatch', control.raw_errors(self.raw(), {'seed': 405}, 1))

    def test_pair_requires_correct_scales_and_identical_model_inputs(self):
        left = {'lora': [{'id': 0, 'scale': 0}], 'messages': [{'role': 'user', 'content': 'exact'}], 'tools': []}
        right = {**copy.deepcopy(left), 'lora': [{'id': 0, 'scale': 1}]}
        self.assertTrue(control.paired_requests_match(left, right))
        right['messages'][0]['content'] = 'different'
        self.assertFalse(control.paired_requests_match(left, right))
        self.assertFalse(control.paired_requests_match(None, None))
        self.assertFalse(control.paired_requests_match(left, left))

    def test_collector_restores_dependencies_after_exception(self):
        saved_sampling, saved_invoke = control.d.original.SAMPLING, control.d.invoke
        with self.assertRaisesRegex(RuntimeError, 'intentional'):
            with control.collector():
                request = control.d.worker_request(SimpleNamespace(endpoint='http://localhost/v1'), Path('/tmp/probe'),
                                                  control.d.load_tasks()[0], 'standard', 404)
                self.assertEqual(request['model']['samplingParams'], control.sampling.settings('original'))
                self.assertEqual(request['maxTurns'], 8)
                raise RuntimeError('intentional')
        self.assertIs(control.d.original.SAMPLING, saved_sampling)
        self.assertIs(control.d.invoke, saved_invoke)

    def test_summary_labels_are_restored_and_empty_pool_is_provisional(self):
        saved = control.sampling.CONDITIONS
        result = control.summarize({})
        self.assertEqual(set(result['cells']['strict']), {'base', 'hermes'})
        self.assertEqual(result['status'], 'provisional')
        self.assertIs(control.sampling.CONDITIONS, saved)

    def test_nonempty_summary_counts_base_hermes_pairs(self):
        checkpoint = {'strict': {'outcome': 'correct', 'harmful': False},
                      'audit': {'outcome': 'correct', 'harmful': False},
                      'elapsed_s': 1, 'completion_tokens': 10, 'actual_requests': 1, 'argument_flags': []}
        rows = {('task', condition): {'task_id': 'task', 'condition': condition,
                'execution_status': 'completed', 'checkpoints': {'8': checkpoint}}
                for condition in control.CONDITIONS}
        result = control.summarize(rows)
        self.assertEqual(result['paired']['strict']['pairs'], 1)
        self.assertEqual(result['cells']['strict']['base']['correct'], 1)


if __name__ == '__main__':
    unittest.main()
