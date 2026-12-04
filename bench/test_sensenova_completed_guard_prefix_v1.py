"""Prefix guard replay preserves the full-pool v2 guard predicates."""
import json
import unittest

from sensenova_completed_guard_prefix_v1 import audit_records
import test_sensenova_completed_guard_audit_v2 as fixtures


class PrefixGuardTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.CompletedGuardAnchorTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def compare(self, records, final_hash='final'):
        old = self.fixture.write(records, final_hash)
        row = json.loads((self.fixture.pool / 'raw.jsonl').read_text())
        row['stage'] = 'cpu'
        new = audit_records((json.dumps(row) + '\n').encode(), records)
        for key in ('errors', 'evidence', 'applicable_writes'):
            self.assertEqual(new[key], old[key])
        self.assertIn('prefix', new['decision'])
        self.assertIn('No cohort completeness', new['scope'])
        return new

    def test_initial_and_late_bound_native_success_match_v2(self):
        for initial in (None, []):
            self.assertFalse(self.compare(self.fixture.fixture(initial))['errors'])

    def test_wrong_anchor_schema_refusal_and_current_hash_match_v2_rejections(self):
        for fault in ('anchor', 'schema', 'repeat', 'hash'):
            records = self.fixture.fixture(initial=[])
            if fault == 'anchor':
                records[1]['response'] = self.fixture.record(0, [], [])['response']
            elif fault == 'schema':
                records[-2]['payload']['tools'] = []
            elif fault == 'repeat':
                records[-1]['payload']['messages'][-1]['content'] = '{"changed":true}'
            self.assertTrue(self.compare(records, 'wrong' if fault == 'hash' else 'final')['errors'])

    def test_prefix_facts_decline_actual_or_unprobed_records(self):
        records = self.fixture.fixture()
        self.fixture.write(records)
        row = json.loads((self.fixture.pool / 'raw.jsonl').read_text())
        row['stage'] = 'cpu'
        raw = (json.dumps(row) + '\n').encode()
        records[0]['forwarded_to_model'] = True
        self.assertTrue(audit_records(raw, records)['errors'])
        records[0]['forwarded_to_model'] = False
        records[1]['cpu_repeat_completed_probe'] = False
        self.assertTrue(audit_records(raw, records)['errors'])
