"""A cache experiment must not silently change prompts, tools or thinking."""
import copy
import unittest

from lfm3_cache_control import payload


class CachePayloadTests(unittest.TestCase):
    def test_only_preregistered_transport_cap_seed_and_cache_fields_change(self):
        original = {'messages': [{'role': 'system', 'content': 'Literal `$(keep)`'},
                                 {'role': 'user', 'content': 'Keep this exact request.'}],
                    'tools': [{'type': 'function', 'function': {'name': 'read', 'parameters': {'type': 'object'}}}],
                    'temperature': .6, 'top_p': .95, 'seed': 2301, 'max_tokens': 8192,
                    'stream': True, 'stream_options': {'include_usage': True}, 'cache_prompt': False,
                    'chat_template_kwargs': {'enable_thinking': True, 'preserve_thinking': True}}
        before = copy.deepcopy(original)
        for index in range(4):
            control = payload(original, 'uncached', index)
            candidate = payload(original, 'within_session', index)
            self.assertFalse(control['cache_prompt'])
            self.assertEqual(candidate['cache_prompt'], index > 0)
            candidate['cache_prompt'] = False
            self.assertEqual(candidate, control)
            allowed = {'seed', 'max_tokens', 'stream', 'stream_options', 'cache_prompt'}
            self.assertEqual({k: v for k, v in control.items() if k not in allowed},
                             {k: v for k, v in original.items() if k not in allowed})
            control['messages'][0]['content'] = 'Changed local copy'
        self.assertEqual(original, before)

    def test_undeclared_conditions_and_extra_contexts_refuse(self):
        for condition, index in [('other', 0), ('uncached', 4), ('within_session', -1)]:
            with self.assertRaises(ValueError):
                payload({}, condition, index)


if __name__ == '__main__':
    unittest.main()
