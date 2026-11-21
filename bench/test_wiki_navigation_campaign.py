"""Exact intervention, immutable first-request boundary and teacher isolation."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import wiki_campaign as shared
import wiki_eof_campaign as paired
import wiki_navigation_campaign as campaign


class NavigationCampaignTests(unittest.TestCase):
    def test_only_navigation_differs_between_conditions(self):
        a, b = [dict(campaign.CONDITIONS[name]) for name in ('full', 'bounded')]
        self.assertEqual(a.pop('navigation'), 'default')
        self.assertEqual(b.pop('navigation'), 'bounded')
        self.assertEqual(a, b)
        self.assertEqual(a['integration'], 'package')
        self.assertEqual(a['read_status'], 'plain')

    def test_first_request_comparison_permits_only_the_exact_final_guidance(self):
        spec = campaign.study()
        a = {'messages': [{'role': 'system', 'content': 'Original instructions.'}, {'role': 'user', 'content': 'Unchanged request.'}], 'tools': ['same'], 'seed': 2307}
        b = copy.deepcopy(a)
        b['messages'][0]['content'] += '\n\n' + spec.first_request_suffix
        encode = lambda value: json.dumps(value).encode()
        paired.compare_first_requests(encode(a), encode(b), spec)
        for changed in ('user', 'tool', 'extra', 'missing'):
            altered = copy.deepcopy(b)
            if changed == 'user': altered['messages'][1]['content'] += ' hint'
            if changed == 'tool': altered['tools'].append('hidden')
            if changed == 'extra': altered['messages'][0]['content'] = 'Injected\n' + altered['messages'][0]['content']
            if changed == 'missing': altered = a
            with self.assertRaisesRegex(RuntimeError, 'beyond the exact'):
                paired.compare_first_requests(encode(a), encode(altered), spec)

    def test_bounded_teacher_uses_only_original_request_terms_without_changing_original(self):
        original = [{'name': 'read', 'arguments': {'path': 'INDEX.md'}},
                    {'name': 'md_focus', 'arguments': {'path': 'secret-target.md', 'kind': 'frontmatter'}}]
        preserved = copy.deepcopy(original)
        candidate = campaign.bounded_teacher(original, 'Find launch milestones and responsible owners.')
        self.assertEqual(original, preserved)
        self.assertEqual(candidate[0]['arguments'], {'path': 'INDEX.md', 'limit': 20})
        query = candidate[1]['arguments']
        self.assertEqual(query['path'], 'INDEX.md')
        self.assertEqual(query['pattern'], 'find|launch|milestones|responsible|owners')
        self.assertNotIn('secret', query['pattern'])
        self.assertEqual(candidate[2:], original[1:])
        with self.assertRaisesRegex(RuntimeError, 'begin with'):
            campaign.bounded_teacher(original[1:], 'Unchanged request.')

    def test_second_seed_stays_blocked_before_full_review(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(work=Path(directory), seed=2308)
            shared.new_json(args.work / 'campaign-manifest.json', {})
            with patch.object(paired, 'verify'):
                with self.assertRaisesRegex(RuntimeError, 'second-seed review gate'):
                    paired.collect(args, campaign.study())
            self.assertFalse((args.work / 'live').exists())


if __name__ == '__main__':
    unittest.main()
