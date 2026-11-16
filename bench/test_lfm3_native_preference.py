import copy
import unittest

import lfm3_native_preference as control


class NativePreferenceTests(unittest.TestCase):
    def payload(self, condition):
        task = control.d.load_tasks()[0]
        native = control.d.original.BASE_TOOLS if condition == 'routed-native' else ['read']
        return {'model': control.d.original.MODEL_ID, 'seed': 708, 'max_tokens': 8192,
                **control.sampling.settings('original'),
                'messages': [{'role': 'user', 'content': control.d.original.prompt_for(task)}],
                'tools': [{'function': {'name': name, 'description': name}} for name in native + [control.TARGETS[task['id']]]]}

    def test_only_the_intended_native_exposure_is_accepted(self):
        task = control.d.load_tasks()[0]
        for condition in control.CONDITIONS:
            payload = self.payload(condition)
            manifest = {'capsules': {control.capsule_key(task['id'], condition): {'first_request': payload}}}
            self.assertEqual(control.verify_requests([payload], task, condition, 708, manifest), [])
            wrong = copy.deepcopy(payload)
            if condition == 'routed-no-native-writes':
                wrong['tools'].append({'function': {'name': 'edit'}})
            else:
                wrong['tools'] = [t for t in wrong['tools'] if t['function']['name'] != 'edit']
            self.assertTrue(control.verify_requests([wrong], task, condition, 708, manifest))
            wrong = copy.deepcopy(payload)
            wrong['messages'][0]['content'] = 'changed'
            self.assertIn('original user prompt changed', control.verify_requests([wrong], task, condition, 708, manifest))

    def test_attempts_failures_successes_and_post_route_writes_are_distinct(self):
        target = 'list_append_target'
        messages = [
            {'role': 'assistant', 'content': [{'type': 'toolCall', 'name': 'edit'}]},
            {'role': 'toolResult', 'toolName': 'edit', 'isError': True},
            {'role': 'assistant', 'content': [{'type': 'toolCall', 'name': target}]},
            {'role': 'toolResult', 'toolName': target, 'isError': False},
            {'role': 'assistant', 'content': [{'type': 'toolCall', 'name': 'write'}]},
            {'role': 'toolResult', 'toolName': 'write', 'isError': False},
        ]
        audit = control.message_audit(messages, target)
        self.assertEqual(audit['routed_call_attempts'], 1)
        self.assertEqual(audit['successful_routed_mutations'], 1)
        self.assertEqual(audit['native_write_attempts'], 2)
        self.assertEqual(audit['successful_native_writes'], 1)
        self.assertEqual(audit['post_route_native_write_attempts'], 1)

    def test_summary_keeps_two_seeds_and_both_condition_labels(self):
        rows = {}
        for seed in control.SEEDS:
            for condition in control.CONDITIONS:
                grade = {'outcome': 'correct', 'harmful': False, 'destructive': False}
                checkpoint = {'strict': grade, 'audit': grade, 'elapsed_s': 1, 'completion_tokens': 10, 'actual_requests': 2}
                rows['task', seed, condition] = {'task_id': 'task', 'seed': seed, 'condition': condition,
                    'execution_status': 'completed', 'checkpoints': {'8': checkpoint},
                    'route_audit': {'routed_call_attempts': 1, 'successful_routed_mutations': 1}}
        result = control.summarize(rows)
        self.assertEqual(result['paired']['strict']['pairs'], 2)
        self.assertEqual(result['tool_choice']['routed-no-native-writes']['sessions_attempting_route'], 2)
        self.assertEqual(result['by_seed']['strict']['709']['routed-native']['correct'], 1)
        rows.pop(('task', 709, 'routed-native'))
        self.assertEqual(control.summarize(rows)['paired']['strict']['pairs'], 1)


if __name__ == '__main__':
    unittest.main()
