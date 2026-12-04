import copy
import unittest

from sensenova_hermes_strict_wire_v1 import sampling_matches


class StrictWireTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'strict_prepared_calls': True, 'sampling': {
            'temperature': 1.0, 'top_p': 0.95, 'top_k': 0, 'min_p': 0.0,
            'repeat_penalty': 1.0, 'presence_penalty': 0.0,
            'chat_template_kwargs': {'enable_thinking': False}}}
        self.payload = {**copy.deepcopy(self.plan['sampling']), 'model': 'sensenova-loop-9b-q8',
            'tool_choice': {'type': 'function', 'function': {'name': 'section_set_level_target'}},
            'tools': [{'type': 'function', 'function': {'name': 'section_set_level_target',
                'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False}}},
                      {'type': 'function', 'function': {'name': 'read_file'}},
                      {'type': 'function', 'function': {'name': 'terminal'}}]}
        self.payload['chat_template_kwargs']['incise_tool_only'] = True

    def test_exact_strict_and_ordinary_requests_preserve_inputs(self):
        before = copy.deepcopy((self.payload, self.plan))
        self.assertTrue(sampling_matches(self.payload, self.plan))
        self.assertEqual((self.payload, self.plan), before)
        self.payload['chat_template_kwargs'].pop('incise_tool_only')
        self.assertTrue(sampling_matches(self.payload, self.plan))

    def test_each_original_sampler_value_remains_exact(self):
        for key, value in [('temperature', 0.9), ('top_p', 0.9), ('top_k', 1), ('min_p', 0.1),
                           ('repeat_penalty', 1.1), ('presence_penalty', 0.1)]:
            with self.subTest(key=key):
                payload = copy.deepcopy(self.payload)
                payload[key] = value
                self.assertFalse(sampling_matches(payload, self.plan))

    def test_flag_cannot_mask_other_template_or_eligibility_changes(self):
        for value in [False, 1, 'true', None]:
            with self.subTest(flag=value):
                payload = copy.deepcopy(self.payload)
                payload['chat_template_kwargs']['incise_tool_only'] = value
                self.assertFalse(sampling_matches(payload, self.plan))
        for change in ('thinking', 'unknown-template-key', 'model', 'disabled', 'choice',
                       'unknown-action', 'missing-terminal', 'duplicate-action', 'open-schema', 'nonempty-schema'):
            payload, plan = copy.deepcopy((self.payload, self.plan))
            with self.subTest(change=change):
                if change == 'thinking': payload['chat_template_kwargs']['enable_thinking'] = True
                elif change == 'unknown-template-key': payload['chat_template_kwargs']['extra'] = 1
                elif change == 'model': payload['model'] = 'other'
                elif change == 'disabled': plan['strict_prepared_calls'] = False
                elif change == 'choice': payload['tool_choice'] = 'auto'
                elif change == 'unknown-action': payload['tool_choice']['function']['name'] = 'read_file'
                elif change == 'missing-terminal': payload['tools'].pop()
                elif change == 'duplicate-action': payload['tools'].append(copy.deepcopy(payload['tools'][0]))
                elif change == 'open-schema': payload['tools'][0]['function']['parameters']['additionalProperties'] = True
                elif change == 'nonempty-schema': payload['tools'][0]['function']['parameters']['properties']['x'] = {}
                self.assertFalse(sampling_matches(payload, plan))
