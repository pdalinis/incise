"""A successful-call anchor accepts late binding and rejects schema drift."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import sensenova_completed_guard_audit_v1 as legacy
from sensenova_completed_guard_audit_v2 import audit


class CompletedGuardAnchorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='incise-guard-audit-')
        self.addCleanup(self.tmp.cleanup)
        self.pool = Path(self.tmp.name)
        self.bound = [{'type': 'function', 'function': {'name': 'bound', 'description': 'Actual binding',
            'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False}}}]

    def call(self, identifier, name='bound'):
        return {'id': identifier, 'type': 'function', 'function': {'name': name, 'arguments': '{}'}}

    def record(self, index, tools, messages, sent=None, probe=False):
        message = {'role': 'assistant', 'content': None, 'tool_calls': [sent]} if sent else {'role': 'assistant', 'content': 'Scripted'}
        return {'case': 'case', 'turn': 1, 'index': index,
            'payload': {'tools': copy.deepcopy(tools), 'messages': copy.deepcopy(messages)},
            'cpu_repeat_completed_probe': probe, 'forwarded_to_model': False,
            'response': {'body': json.dumps({'choices': [{'message': message}]})}}

    def fixture(self, initial=None):
        success = {'changed': True, 'validated': True, 'path': 'README.md', 'hash': 'final'}
        history = [{'role': 'assistant', 'tool_calls': [self.call('write')]},
                   {'role': 'tool', 'tool_call_id': 'write', 'content': json.dumps(success)}]
        records = []
        if initial is not None:
            records.append(self.record(0, initial, []))
        records.append(self.record(len(records), self.bound, [], self.call('write')))
        records.append(self.record(len(records), self.bound, history, self.call('repeat'), True))
        history += [{'role': 'assistant', 'tool_calls': [self.call('repeat')]},
                    {'role': 'tool', 'tool_call_id': 'repeat', 'content': '{"error":"already succeeded"}'}]
        records.append(self.record(len(records), self.bound, history))
        return records

    def write(self, records, final_hash='final', **summary):
        row = {'case_id': 'case', 'turn': 1, 'documents': {'README.md': 'Synthetic data'},
               'final_tree': {'README.md': final_hash}}
        (self.pool / 'raw.jsonl').write_text(json.dumps(row) + '\n')
        (self.pool / 'responses.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
        (self.pool / 'summary.json').write_text(json.dumps({'stage': 'cpu',
            'actual_provider_requests': 0, 'stopped': None, **summary}))
        return audit(self.pool)

    def test_initial_binding_preserves_legacy_pass(self):
        current = self.write(self.fixture())
        self.assertEqual(current['errors'], [])
        self.assertEqual(legacy.audit(self.pool)['errors'], [])
        self.assertTrue(current['evidence'][0]['same_turn_initial_declarations'])

    def test_late_binding_uses_successful_frame_and_retains_initial_difference(self):
        current = self.write(self.fixture(initial=[]))
        self.assertEqual(current['errors'], [])
        self.assertTrue(current['evidence'][0]['same_declarations'])
        self.assertFalse(current['evidence'][0]['same_turn_initial_declarations'])
        self.assertEqual(current['evidence'][0]['reference_frame'], 1)
        self.assertTrue(legacy.audit(self.pool)['errors'])

    def test_restoring_opening_schema_does_not_mask_successful_schema_change(self):
        placeholder = copy.deepcopy(self.bound)
        placeholder[0]['function']['description'] = 'Opening placeholder'
        records = self.fixture(initial=placeholder)
        records[-2]['payload']['tools'] = copy.deepcopy(placeholder)
        records[-1]['payload']['tools'] = copy.deepcopy(placeholder)
        current = self.write(records)
        self.assertTrue(current['errors'])
        self.assertFalse(current['evidence'][0]['same_declarations'])
        self.assertTrue(current['evidence'][0]['same_turn_initial_declarations'])
        self.assertEqual(legacy.audit(self.pool)['errors'], [])

    def test_missing_or_duplicate_actual_call_anchor_fails(self):
        for duplicate in (False, True):
            records = self.fixture(initial=[])
            if duplicate:
                records[0]['response'] = copy.deepcopy(records[1]['response'])
            else:
                records[1]['response'] = self.record(0, [], [])['response']
            result = self.write(records)
            self.assertTrue(any('anchor' in str(e) for e in result['errors']))

    def test_schema_drift_unadvertised_call_repeat_success_and_hash_change_fail(self):
        for fault in ('schema', 'unadvertised', 'repeat', 'hash'):
            records = self.fixture()
            if fault == 'schema':
                records[1]['payload']['tools'][0]['function']['parameters']['properties'] = {'new': {'type': 'string'}}
            elif fault == 'unadvertised':
                records[1]['payload']['tools'] = []
            elif fault == 'repeat':
                records[2]['payload']['messages'][-1]['content'] = '{"changed":true}'
            result = self.write(records, final_hash='wrong' if fault == 'hash' else 'final')
            self.assertTrue(result['errors'], fault)

    def test_scope_incomplete_and_unprobed_retention_fail(self):
        for summary in ({'stage': 'live'}, {'actual_provider_requests': 1}, {'stopped': 'incomplete'}):
            self.assertTrue(self.write(self.fixture(), **summary)['errors'])
        records = self.fixture()
        records[1]['cpu_repeat_completed_probe'] = False
        self.assertTrue(any('not probed' in str(e) for e in self.write(records)['errors']))


if __name__ == '__main__':
    unittest.main()
