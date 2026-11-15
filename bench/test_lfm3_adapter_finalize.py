import unittest

import lfm3_adapter_finalize as finalize


class FinalizerTests(unittest.TestCase):
    def test_pairs_use_adapter_labels_and_preserve_collector_analysis(self):
        rows = []
        for task, base, hermes in [('both', True, True), ('base-only', True, False), ('hermes-only', False, True)]:
            for condition, correct in [('base', base), ('hermes', hermes)]:
                grade = {'outcome': 'correct' if correct else 'wrong'}
                rows.append({'task_id': task, 'condition': condition,
                             'checkpoints': {'8': {'strict': grade, 'audit': grade}}})
        original = {'paired': {'strict': {'pairs': 0}}, 'cells': {'unchanged': True}}
        result = finalize.corrected_analysis(original, rows)
        self.assertEqual(result['paired']['strict']['pairs'], 3)
        self.assertEqual(result['paired']['strict']['left_only_correct'], 1)
        self.assertEqual(result['paired']['strict']['right_only_correct'], 1)
        self.assertEqual(original['paired']['strict']['pairs'], 0)
        self.assertEqual(result['cells'], original['cells'])


if __name__ == '__main__':
    unittest.main()
