"""Independent expected section identities, shared with the Rust regression test."""
import json
from pathlib import Path
import unittest

import incise_ops as oracle


class LiteralSectionAddresses(unittest.TestCase):
    def test_published_paths_and_ambiguous_interpretations(self):
        fixture = Path(__file__).resolve().parent.parent / 'crates/incise-core/tests/fixtures/literal_section_addresses.json'
        cases = json.loads(fixture.read_text())
        self.assertGreaterEqual(len(cases), 20)
        for case in cases:
            with self.subTest(case=case['name']):
                source, address = case['source'], case['address']
                if 'expected_index' in case:
                    expected = oracle.find_sections(source)[case['expected_index']]
                    actual = oracle.resolve_section(source, address)
                    self.assertEqual((actual.start, actual.path), (expected.start, expected.path))
                    if 'expected_after' in case:
                        after, error = oracle.apply_op(source, 'section-append',
                                                       dict(section=address, text='Added.'))
                        self.assertIsNone(error)
                        self.assertEqual(after, case['expected_after'])
                else:
                    with self.assertRaises(oracle.OpError) as caught:
                        oracle.resolve_section(source, address)
                    if 'expected_error' in case:
                        self.assertEqual(str(caught.exception), case['expected_error'])
                    else:
                        self.assertIn(case['expected_error_contains'], str(caught.exception))
                    after, error = oracle.apply_op(source, 'section-append',
                                                   dict(section=address, text='Added.'))
                    self.assertIsNone(after)
                    self.assertEqual(error, str(caught.exception))


if __name__ == '__main__':
    unittest.main()
