"""Synthetic accounting and transition checks, never real wiki payloads."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wiki_context_cache_analysis as audit


def request():
    return {'tools': [{'function': {'name': 'alpha', 'parameters': {'type': 'object'}}}],
            'messages': [{'role': 'system', 'content': 'rules'}, {'role': 'user', 'content': 'task'}]}


class CacheAuditTests(unittest.TestCase):
    def test_surfaces_and_order_are_independent_of_history_growth(self):
        original = request()
        changed = copy.deepcopy(original)
        changed['messages'].append({'role': 'assistant', 'content': 'answer'})
        self.assertEqual(audit.transition(None, original), 'first')
        self.assertEqual(audit.transition(original, changed), 'unchanged')
        changed['tools'].append({'function': {'name': 'beta'}})
        self.assertEqual(audit.transition(original, changed), 'tools_only')
        changed['tools'].reverse()
        self.assertEqual(audit.transition(changed, {**changed, 'tools': list(reversed(changed['tools']))}), 'tools_only')
        changed['messages'].insert(1, {'role': 'developer', 'content': 'more rules'})
        self.assertEqual(audit.transition(original, changed), 'tools_and_system')
        changed['tools'] = original['tools']
        self.assertEqual(audit.transition(original, changed), 'system_only')

    def test_missing_timings_are_counted_and_not_zero_cost(self):
        known = {'cache_n': 12, 'prompt_n': 4, 'prompt_ms': 8, 'predicted_n': 2, 'predicted_ms': 20}
        rows = [{'timings': timing, 'tool_chars': 10, 'system_chars': 30} for timing in (known, None)]
        result = audit.summarize(rows)
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(result['requests_missing_timings'], 1)
        self.assertEqual(result['timing_medians_observed_only']['prompt_ms'], 8)
        self.assertEqual(result['aggregate_cached_fraction_observed_only'], .75)
        empty = audit.summarize([])
        self.assertIsNone(empty['aggregate_cached_fraction_observed_only'])
        self.assertIsNone(empty['timing_medians_observed_only']['prompt_ms'])

    def test_request_sequence_keeps_deadline_without_raw_and_checks_cache_policy(self):
        with TemporaryDirectory() as name:
            trace = Path(name)
            for i in (1, 2):
                (trace / f'request-{i:04d}.json').write_text(json.dumps({**request(), 'cache_prompt': i > 1}))
            rows = audit.collect(trace)
            self.assertEqual([row['transition'] for row in rows], ['first', 'unchanged'])
            self.assertTrue(all(row['timings'] is None for row in rows))
            second = trace / 'request-0002.json'
            second.write_text(json.dumps({**request(), 'cache_prompt': False}))
            with self.assertRaisesRegex(ValueError, 'cache policy'): audit.collect(trace)
            second.rename(trace / 'request-0003.json')
            with self.assertRaisesRegex(ValueError, 'contiguous'): audit.collect(trace)

    def test_terminal_evidence_refusal_precedes_private_request_loading(self):
        with (patch.object(audit.evidence, 'check_proof', side_effect=RuntimeError('not terminal')),
              patch.object(audit.evidence, 'sealed_review') as sealed,
              patch.object(audit, 'collect') as collect):
            from types import SimpleNamespace
            with self.assertRaisesRegex(RuntimeError, 'not terminal'):
                audit.analyze(SimpleNamespace(proof=Path('/unused')))
            sealed.assert_not_called()
            collect.assert_not_called()


if __name__ == '__main__': unittest.main()
