"""A list's address question must not discard its actual structured inspection."""
import hashlib
import json
import unittest

import test_sensenova_list_observation_v1 as existing


class ListPathQueryTests(unittest.TestCase):
    setUp = existing.ListObservationTests.setUp
    prepare = existing.ListObservationTests.prepare

    def test_missing_descendant_question_supplies_actual_absence_evidence(self):
        prompt = (f'Inspect the list under Ops > Queue > Archived in `{self.path}`. '
                  'Report whether that full heading path exists. Do not edit any files.')
        self.assertIsNone(self.plugin.safe_routed.request_family(prompt))
        policy = self.prepare(prompt)
        value = json.loads(policy.context.split('Actual absent-list address observation: ', 1)[1])
        self.assertFalse(value['requested_list_exists'])
        self.assertFalse(value['requested_heading_exists'])
        self.assertEqual(value['requested_heading'], 'Ops > Queue > Archived')
        self.assertEqual(value['readers'], ['lists', 'outline'])
        self.assertEqual(value['hash'], hashlib.sha256(self.original.encode()).hexdigest())
        self.assertEqual(self.path.read_text(), self.original)

    def test_existing_list_question_has_complete_scoped_items_and_address(self):
        prompt = (f'Read the list under Ops > Queue in `{self.path}`. '
                  'Report its items and full heading path. Do not edit any files.')
        self.assertIsNone(self.plugin.safe_routed.request_family(prompt))
        value = json.loads(self.prepare(prompt).context.split('Actual list observation: ', 1)[1])
        self.assertEqual(value['list_heading'], 'Handbook > Ops > Queue')
        self.assertEqual(value['count'], 3)
        self.assertEqual([i['text'] for i in value['items']],
                         ['audit local cache', 'ship draft', 'ship draft'])
        self.assertEqual(value['readers'], ['lists', 'items'])
        self.assertTrue(value['complete'])

    def test_other_families_and_ambiguous_primary_address_keep_fallback(self):
        prompts = [
            f'Read the list under Ops > Queue in `{self.path}`. Report its heading path and the table rows. Do not edit any files.',
            f'Read the list and section under Ops > Queue in `{self.path}`. Report the full heading path. Do not edit any files.',
            f'Read the list under the heading path Ops > Queue in `{self.path}`. Report whether it exists. Do not edit any files.',
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                context = self.prepare(prompt).context
                self.assertNotIn('Actual list observation:', context)
                self.assertNotIn('Actual absent-list address observation:', context)
        self.assertEqual(self.path.read_text(), self.original)


if __name__ == '__main__':
    unittest.main()
