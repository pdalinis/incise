"""Hash-bound verification must not turn informational findings into clean status."""
from importlib import import_module
import unittest
from sensenova_test_plugin_v1 import load_plugin


class CheckStatusTests(unittest.TestCase):
    def setUp(self):
        plugin = load_plugin()
        self.verifier = import_module(plugin.__name__ + '.workflow_verification')
        self.path = '/private/tmp/check-status.md'

    def test_actual_status_and_all_repair_classes_retained_without_extra_calls(self):
        for status in ('clean', 'info', 'warning', 'error'):
            with self.subTest(status=status):
                findings = [] if status == 'clean' else [{'code': mode, 'repair_class': mode}
                    for mode in ('automatic', 'explicit', 'manual')]
                report = {'schema_version': 1, 'path': self.path, 'hash': 'a' * 64,
                          'status': status, 'findings': findings}
                calls = []
                def invoke(args):
                    calls.append(args)
                    return 0, report, ''
                value = self.verifier.verify(self.path, 'a' * 64, invoke, lambda _: None)
                self.assertTrue(value['verified'])
                self.assertIs(value['report'], report)
                self.assertEqual(calls, [['check', self.path]])
                self.assertIn(f'{status}; {len(findings)} finding', value['message'])
                self.assertEqual('not clean' in value['message'], status != 'clean')

    def test_stale_report_cannot_be_described_as_current_verified_status(self):
        report = {'schema_version': 1, 'hash': 'b' * 64, 'status': 'info', 'findings': []}
        value = self.verifier.verify(self.path, 'a' * 64, lambda _: (0, report, ''), lambda _: None)
        self.assertFalse(value['verified'])
        self.assertNotIn('info;', value['message'])
        self.assertIn('could not be verified', value['message'])


if __name__ == '__main__':
    unittest.main()
