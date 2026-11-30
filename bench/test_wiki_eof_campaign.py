"""Conservative runtime cleanup and explicit EOF-study condition contracts."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import wiki_campaign as shared
import wiki_eof_campaign as campaign


class EofCampaignTests(unittest.TestCase):
    def test_only_reader_status_differs_between_the_declared_conditions(self):
        self.assertEqual(campaign.CONDITIONS, {
            'plain': {'focus': True, 'read_status': 'plain'},
            'eof': {'focus': True, 'read_status': 'eof'}})

    def test_immediate_busy_slot_or_extra_slot_refuses_without_retry(self):
        with patch.object(shared, 'get_json', return_value=[{'is_processing': True}]) as query:
            with self.assertRaisesRegex(RuntimeError, 'stop without retry'):
                campaign.wait_idle(0)
            self.assertEqual(query.call_count, 1)
        with patch.object(shared, 'get_json', return_value=[{'is_processing': False}] * 2):
            with self.assertRaisesRegex(RuntimeError, 'single-slot'):
                campaign.wait_idle(10)

    def test_own_cleanup_tail_waits_for_idle_without_inference(self):
        with patch.object(shared, 'get_json', side_effect=[[{'is_processing': True}], [{'is_processing': False}]]) as query:
            with patch.object(campaign.time, 'sleep') as sleep:
                campaign.wait_idle(10)
            self.assertEqual(query.call_args_list[0].args, ('/slots',))
            self.assertEqual(query.call_args_list[1].args, ('/slots',))
            sleep.assert_called_once_with(.1)

    def test_cleanup_wait_is_bounded_and_busy_is_not_treated_as_terminal_idle(self):
        with patch.object(shared, 'get_json', return_value=[{'is_processing': True}]):
            with patch.object(campaign.time, 'monotonic', side_effect=[0., 0., 11.]):
                with patch.object(campaign.time, 'sleep'):
                    with self.assertRaisesRegex(RuntimeError, 'after bounded cleanup'):
                        campaign.wait_idle(10)

    def test_second_seed_cannot_advance_without_a_complete_review_gate(self):
        args = SimpleNamespace(seed=2306)
        with tempfile.TemporaryDirectory() as directory:
            args.work = Path(directory)
            shared.new_json(args.work / 'campaign-manifest.json', {})
            with patch.object(campaign, 'verify'):
                with self.assertRaisesRegex(RuntimeError, 'second-seed review gate'):
                    campaign.collect(args)
            self.assertFalse((args.work / 'live').exists())


if __name__ == '__main__':
    unittest.main()
