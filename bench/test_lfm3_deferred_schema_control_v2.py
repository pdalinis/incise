"""Synthetic prospective public-history control qualification checks."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import lfm3_deferred_schema_control_v2 as control
from test_lfm3_deferred_schema import history
from test_lfm3_deferred_schema_control import records as old_records


def originals():
    first, active, consumed = history()
    second = copy.deepcopy(first)
    second['messages'] += [{'role': 'assistant', 'content': 'read'}, {'role': 'tool', 'content': 'Public source.'}]
    active['messages'] = copy.deepcopy(second['messages']) + active['messages'][1:]
    consumed['messages'] = copy.deepcopy(active['messages']) + consumed['messages'][-2:]
    return [first, second, active, consumed]


def records():
    result = old_records()
    for row in result: row['seed'] += 2
    return result


class PublicHistoryControlTests(unittest.TestCase):
    def test_payloads_preserve_source_sampling_and_messages_except_treatment_and_fixed_budget(self):
        source = originals()
        for request in source:
            request.update(temperature=.6, top_p=.95, cache_prompt=True, stream=True, stream_options={'include_usage': True},
                           chat_template_kwargs={'enable_thinking': True, 'preserve_thinking': True})
        before = copy.deepcopy(source)
        rows = control.payloads(source)
        self.assertEqual(len(rows), 16)
        self.assertEqual([row['condition'] for row in rows[::4]], ['control', 'deferred', 'deferred', 'control'])
        for row in rows:
            request = row['payload']
            self.assertIs(request['cache_prompt'], row['index'] > 1)
            self.assertFalse(request['stream'])
            self.assertNotIn('stream_options', request)
            self.assertEqual(request['max_tokens'], 128)
            self.assertEqual(request['temperature'], .6)
            self.assertEqual(request['chat_template_kwargs'], before[0]['chat_template_kwargs'])
            if row['condition'] == 'control':
                self.assertEqual(request['messages'], source[row['index'] - 1]['messages'])
                self.assertEqual(request['tools'], source[row['index'] - 1]['tools'])
        self.assertEqual(source, before)

    def test_positive_unchanged_menu_check_is_required_in_all_episodes(self):
        result = control.evaluate(records())
        self.assertTrue(result['mechanism_gate_passed'])
        self.assertFalse(result['workflow_efficacy_established'])
        self.assertFalse(result['release_gate_passed'])
        for index in (1, 5, 9, 13):
            rows = records(); rows[index]['timings']['cache_n'] = 0
            result = control.evaluate(rows)
            self.assertFalse(result['all_unchanged_menu_positive_cache_checks_passed'])
            self.assertFalse(result['mechanism_gate_passed'])

    def test_each_seed_must_beat_control_and_cache_both_transitions(self):
        for index in (6, 7, 14, 15):
            for key, value in (('cache_n', 0), ('prompt_ms', 1000)):
                rows = records(); rows[index]['timings'][key] = value
                self.assertFalse(control.evaluate(rows)['mechanism_gate_passed'])
        rows = records(); rows[0]['timings']['cache_n'] = 1
        self.assertFalse(control.evaluate(rows)['mechanism_gate_passed'])

    def test_missing_duplicate_and_invalid_cost_refuse(self):
        rows = records()
        for invalid in (rows[:-1], rows[:-1] + [copy.deepcopy(rows[0])]):
            with self.assertRaises(ValueError): control.evaluate(invalid)
        for value in (None, -1, True, float('inf'), float('nan')):
            rows = records(); rows[0]['timings']['prompt_ms'] = value
            with self.assertRaises(RuntimeError): control.evaluate(rows)

    def test_analysis_refuses_live_before_accessing_frozen_data(self):
        with (patch.object(control.shared, 'load', return_value={'phase': 'running', 'completed': 15, 'total': 16}) as load,
              patch.object(control, 'frozen') as frozen):
            with self.assertRaisesRegex(RuntimeError, 'before complete'):
                control.analyze(Path('/private/tmp/unused-test'))
            frozen.assert_not_called()
            self.assertEqual(load.call_count, 1)


if __name__ == '__main__': unittest.main()
