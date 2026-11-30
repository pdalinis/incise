import copy
import unittest
from unittest.mock import patch

import lfm3_continuation_control as control


class ContinuationTests(unittest.TestCase):
    def test_only_new_reasoning_changes_within_each_pair(self):
        originals = [{'messages': [{'role': 'tool', 'content': 'exact history'}],
                      'tools': [{'function': {'name': 'kept'}}],
                      'chat_template_kwargs': {'enable_thinking': True, 'preserve_thinking': True}}
                     for _ in range(2)]
        before = copy.deepcopy(originals);rows = control.payloads(originals)
        self.assertEqual(originals, before);self.assertEqual(len(rows), 8)
        self.assertEqual([r['condition'] for r in rows], ['on', 'off', 'on', 'off', 'off', 'on', 'off', 'on'])
        for index in range(0, 8, 2):
            a, b = [copy.deepcopy(r['payload']) for r in rows[index:index + 2]]
            self.assertNotEqual(a['chat_template_kwargs']['enable_thinking'], b['chat_template_kwargs']['enable_thinking'])
            a['chat_template_kwargs'].pop('enable_thinking');b['chat_template_kwargs'].pop('enable_thinking')
            self.assertEqual(a, b);self.assertIs(a['cache_prompt'], False)

    def test_native_render_must_change_only_the_generation_suffix(self):
        self.assertTrue(control.suffix_only('history<think>', 'history<think></think>'))
        self.assertFalse(control.suffix_only('history<think>', 'different<think></think>'))
        self.assertFalse(control.suffix_only('history<think>', 'history<think>'))

    def test_append_endpoint_rejects_caps_wrong_values_and_extra_actions(self):
        call = {'function': {'name': 'focus_list_append', 'arguments': '{"text":"Archive note: `$(printf keep)`"}'}}
        data = {'choices': [{'finish_reason': 'tool_calls', 'message': {'tool_calls': [call]}}]}
        self.assertTrue(control.exact_append(data))
        for args in ('{"text":"different"}', '{"text":"Archive note: `$(printf keep)`","checked":true}',
                     '{"text":"Archive note: `$(printf keep)`","path":"guessed"}', 'malformed'):
            wrong = copy.deepcopy(data);wrong['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = args
            self.assertFalse(control.exact_append(wrong))
        capped = copy.deepcopy(data);capped['choices'][0]['finish_reason'] = 'length'
        self.assertFalse(control.exact_append(capped))
        multiple = copy.deepcopy(data);multiple['choices'][0]['message']['tool_calls'].append(call)
        self.assertFalse(control.exact_append(multiple))

    def test_cleanup_failure_is_data_for_the_ledger(self):
        with patch.object(control.prior, 'idle', side_effect=TimeoutError('slot timeout')):
            self.assertEqual(control.cleanup(), (False, 'TimeoutError: slot timeout'))
        with patch.object(control.time, 'monotonic', side_effect=[0, 61]):
            with patch.object(control.prior, 'idle') as idle:
                self.assertEqual(control.cleanup(), (False, 'Bounded idle cleanup expired'))
                idle.assert_not_called()


if __name__ == '__main__': unittest.main()
