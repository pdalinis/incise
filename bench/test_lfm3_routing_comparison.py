import copy
from pathlib import Path
from types import SimpleNamespace
import unittest

import lfm3_routing_comparison as control


class RoutingTests(unittest.TestCase):
    def row(self, seed, condition, correct=True):
        grade = {'outcome': 'correct' if correct else 'wrong', 'harmful': not correct, 'destructive': False}
        checkpoint = {'strict': grade, 'audit': grade, 'elapsed_s': 2, 'completion_tokens': 10, 'actual_requests': 2}
        return {'task_id': 'task', 'seed': seed, 'condition': condition,
                'execution_status': 'completed', 'checkpoints': {'8': checkpoint}}

    def test_pairing_retains_both_seeds_and_excludes_unmatched_sessions(self):
        rows = {('task', seed, condition): self.row(seed, condition, condition == 'lfm3-routed')
                for seed in control.SEEDS for condition in control.CONDITIONS}
        result = control.summarize(rows)
        self.assertEqual(result['paired']['strict']['pairs'], 2)
        self.assertEqual(result['paired']['strict']['right_only_correct'], 2)
        self.assertEqual(result['cells']['strict']['lfm3-routed']['correct'], 2)
        self.assertEqual(result['by_seed']['strict']['607']['lfm3-routed']['n'], 1)
        rows.pop(('task', 607, 'standard'))
        self.assertEqual(control.summarize(rows)['paired']['strict']['pairs'], 1)

    def payload(self):
        task = control.d.load_tasks()[0]
        return {'model': control.d.original.MODEL_ID, 'seed': 606, 'max_tokens': 8192,
                **control.sampling.settings('original'),
                'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
                'tools': [{'function': {'name': name, 'description': name}} for name in
                          control.d.original.BASE_TOOLS + control.d.original.INCISE_TOOLS]}

    def test_capsule_rejects_changed_user_prompt_schema_or_adapter(self):
        task = control.d.load_tasks()[0]
        payload = self.payload()
        manifest = {'capsules': {control.capsule_key(task['id'], 'standard'): {'first_request': payload}}}
        self.assertEqual(control.verify_requests([payload], task, 'standard', 606, manifest), [])
        other_seed = {**copy.deepcopy(payload), 'seed': 607}
        self.assertEqual(control.verify_requests([other_seed], task, 'standard', 607, manifest), [])
        wrong = copy.deepcopy(payload)
        wrong['messages'][0]['content'] = 'changed'
        self.assertIn('original user prompt changed', control.verify_requests([wrong], task, 'standard', 606, manifest))
        wrong = copy.deepcopy(payload)
        wrong['tools'][0]['function']['description'] = 'changed'
        self.assertIn('tool definition differs from preflight capsule', control.verify_requests([wrong], task, 'standard', 606, manifest))
        wrong = {**copy.deepcopy(payload), 'lora': [{'id': 0, 'scale': 0}]}
        self.assertIn('unexpected adapter request', control.verify_requests([wrong], task, 'standard', 606, manifest))

    def test_raw_contract_requires_base_model_seed_and_completed_generation(self):
        raw = {'status': 200, 'wire': 'data', 'slots': [{'is_processing': False, 'generated': 'text',
            'prompt': 'rendered', 'params': {'seed': 606, 'lora': []}}]}
        self.assertEqual(control.raw_errors(raw, {'seed': 606}), [])
        self.assertIn('effective seed mismatch', control.raw_errors(raw, {'seed': 607}))
        raw['slots'][0]['params']['lora'] = [{'id': 0, 'scale': 0}]
        self.assertIn('unexpected effective adapter', control.raw_errors(raw, {'seed': 606}))

    def test_collector_restores_globals_and_both_profiles_start_with_standard_tools(self):
        saved = control.d.original.SAMPLING, control.d.invoke, control.d.tools_for, control.d.verify_requests
        with self.assertRaisesRegex(RuntimeError, 'intentional'):
            with control.collector():
                request = control.d.worker_request(SimpleNamespace(endpoint='http://localhost/v1'),
                    Path('/tmp/probe'), control.d.load_tasks()[0], 'lfm3-routed', 606)
                self.assertEqual(set(request['tools']), set(control.d.original.BASE_TOOLS +
                    control.d.original.INCISE_TOOLS + list(control.TARGETS.values())))
                self.assertEqual(request['maxTurns'], 8)
                self.assertEqual(request['model']['samplingParams']['repeat_last_n'], 64)
                raise RuntimeError('intentional')
        self.assertEqual((control.d.original.SAMPLING, control.d.invoke, control.d.tools_for, control.d.verify_requests), saved)

    def test_ideal_section_calls_use_published_object_addresses(self):
        for task in control.d.load_tasks():
            for call in control.standard_ideal_calls(task):
                if call['name'] == 'section_edit':
                    self.assertIsInstance(call['arguments']['section'], dict)
                    self.assertIn('heading', call['arguments']['section'])
                    self.assertNotIn('body', call['arguments'])


if __name__ == '__main__':
    unittest.main()
