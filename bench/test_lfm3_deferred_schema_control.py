"""Synthetic prospective diagnostic payload and decision-rule checks."""
import copy
import unittest

import lfm3_deferred_schema_control as control


def records():
    return [{'seed': seed, 'condition': arm, 'index': index,
             'timings': {'cache_n': 0 if index == 1 else 100, 'prompt_n': 50,
                         'prompt_ms': 20 if arm == 'control' else 10, 'predicted_n': 5, 'predicted_ms': 5}}
            for seed in (2317, 2318) for arm in ('control', 'deferred') for index in range(1, 5)]


class ControlTests(unittest.TestCase):
    def test_fixed_payload_population_cold_starts_and_reasoning_preserved(self):
        payloads = control.payloads()
        self.assertEqual(len(payloads), 16)
        self.assertEqual([row['condition'] for row in payloads[::4]], ['control', 'deferred', 'deferred', 'control'])
        for row in payloads:
            request = row['payload']
            self.assertIs(request['cache_prompt'], row['index'] > 1)
            self.assertEqual(request['max_tokens'], 128)
            self.assertEqual(request['seed'], row['seed'])
            self.assertEqual(request['chat_template_kwargs'], {'enable_thinking': True, 'preserve_thinking': True})
            for message in request['messages']:
                for call in message.get('tool_calls', []):
                    self.assertIsInstance(call['function']['arguments'], str)
        self.assertEqual(control.payloads(), payloads)

    def test_mechanism_gate_never_implies_workflow_or_release_pass(self):
        result = control.evaluate(records())
        self.assertTrue(result['mechanism_gate_passed'])
        self.assertFalse(result['workflow_efficacy_established'])
        self.assertFalse(result['release_gate_passed'])
        for mutate in (lambda rows: rows[0]['timings'].update(cache_n=1),
                       lambda rows: rows[6]['timings'].update(cache_n=0),
                       lambda rows: rows[14]['timings'].update(prompt_ms=100)):
            rows = records()
            mutate(rows)
            self.assertFalse(control.evaluate(rows)['mechanism_gate_passed'])

    def test_missing_duplicate_or_invalid_evidence_refuses(self):
        rows = records()
        for invalid in (rows[:-1], rows[:-1] + [copy.deepcopy(rows[0])]):
            with self.assertRaises(ValueError): control.evaluate(invalid)
        for value in (None, -1, True, float('nan'), float('inf')):
            rows = records()
            rows[0]['timings']['prompt_ms'] = value
            with self.assertRaises(RuntimeError): control.evaluate(rows)


if __name__ == '__main__': unittest.main()
