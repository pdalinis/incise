"""The actual product receipt must distinguish check findings from edit outcomes."""
import unittest
from importlib import import_module
from sensenova_test_plugin_v1 import load_plugin


class VerificationMessageTests(unittest.TestCase):
    def test_bound_report_exposes_actual_status_count_and_evidence_limits(self):
        plugin = load_plugin()
        verify = import_module(plugin.__name__ + '.workflow_verification').verify
        for status, findings in [('clean', []), ('info', [{'code': 'alignment'}]),
                                 ('warning', [{'repair_class': 'manual'}]),
                                 ('error', [{'code': 'ambiguous'}, {'code': 'unsafe'}])]:
            with self.subTest(status=status):
                report = {'schema_version': 1, 'hash': 'a' * 64, 'status': status, 'findings': findings}
                value = verify(
                    '/private/tmp/receipt.md', 'a' * 64, lambda _: (0, report, ''), lambda _: None)
                self.assertTrue(value['verified'])
                self.assertIs(value['report'], report)
                self.assertIn(f'{status}; {len(findings)} finding(s)', value['message'])
                self.assertIn('No repairs applied.', value['message'])
                self.assertIn('does not confirm requested values, item counts, checkbox states', value['message'])
                self.assertIn('edit outcomes separately from checker findings', value['message'])

    def test_unbound_report_cannot_gain_a_validation_message(self):
        plugin = load_plugin()
        verify = import_module(plugin.__name__ + '.workflow_verification').verify
        report = {'schema_version': 1, 'hash': 'b' * 64, 'status': 'clean', 'findings': []}
        value = verify(
            '/private/tmp/receipt.md', 'a' * 64, lambda _: (0, report, ''), lambda _: None)
        self.assertFalse(value['verified'])
        self.assertIn('Do not claim validation.', value['message'])
        self.assertNotIn('matches the edit hash', value['message'])


if __name__ == '__main__':
    unittest.main()
