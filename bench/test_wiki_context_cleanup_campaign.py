import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wiki_context_cleanup_campaign as campaign
import wiki_eof_campaign as paired
import wiki_pilot as intake


class CleanupContextTests(unittest.TestCase):
    def test_new_policy_is_explicit_and_legacy_policy_retains_its_defaults(self):
        spec = campaign.study(SimpleNamespace(conditions={}, control_package=Path('/old/index.ts'), package=Path('/new/index.ts')))
        self.assertEqual(spec.seeds, (2315, 2316))
        self.assertEqual(spec.slot_cleanup_seconds, 60)
        self.assertTrue(spec.record_slot_cleanup)
        self.assertIs(spec.source_guard, campaign.archive_guard)
        self.assertEqual(paired.EOF_STUDY.slot_cleanup_seconds, 10)
        self.assertFalse(paired.EOF_STUDY.record_slot_cleanup)
        self.assertIsNone(paired.EOF_STUDY.source_guard)

    def fixture(self):
        temp = tempfile.TemporaryDirectory(prefix='incise-cleanup-source-test-')
        self.addCleanup(temp.cleanup)
        root = Path(temp.name); source = root / 'source'; source.mkdir()
        (source / 'note.md').write_text('# Note\n\nOriginal source.\n')
        pack = {'schema_version': 1, 'stamp_date': '2026-11-21', 'files': ['note.md'], 'tasks': [{
            'id': 'pilot-001', 'category': 'read', 'provenance': 'authored-from-real-documents',
            'prompt': 'Read the note.', 'inputs': ['note.md'], 'expected_files': {}, 'reviewed': True,
            'rubric': {'reference': 'Original source.', 'requirements': ['Answer from the note.']}}]}
        tasks = root / 'tasks.json'; tasks.write_text(json.dumps(pack)); work = root / 'work'
        intake.prepare(source, tasks, work)
        (source / 'note.md').chmod(0o400); source.chmod(0o500)
        def restore():
            source.chmod(0o700)
            for path in source.rglob('*'):
                if path.is_file() and not path.is_symlink(): path.chmod(0o600)
        self.addCleanup(restore)
        return source, work

    def test_archive_guard_rejects_extra_files_and_writable_archive(self):
        source, work = self.fixture(); campaign.archive_guard(work)
        source.chmod(0o700)
        with self.assertRaisesRegex(RuntimeError, 'writable'):
            campaign.archive_guard(work)
        (source / 'extra.txt').write_text('Extra public fixture.')
        (source / 'extra.txt').chmod(0o400); source.chmod(0o500)
        with self.assertRaisesRegex(RuntimeError, 'extra files'):
            campaign.archive_guard(work)

    def test_archive_guard_rejects_links_and_special_files(self):
        for kind in ('link', 'fifo'):
            with self.subTest(kind=kind):
                source, work = self.fixture(); source.chmod(0o700)
                if kind == 'link': (source / 'extra').symlink_to(source / 'note.md')
                else: os.mkfifo(source / 'extra')
                source.chmod(0o500)
                with self.assertRaisesRegex(RuntimeError, 'link or special'):
                    campaign.archive_guard(work)

    def test_accounted_cleanup_preserves_session_and_includes_full_attempt_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory); row = {'task_id': 'pilot-001', 'condition': 'candidate', 'elapsed_s': 5.}
            with patch.object(paired, 'wait_idle') as wait, patch.object(paired.time, 'monotonic', side_effect=[3., 10.]):
                paired.accounted_cleanup(destination, row, 0., 60)
            wait.assert_called_once_with(60, request_timeout=5)
            record = json.loads((destination / 'slot-cleanup.jsonl').read_text())
            self.assertTrue(record['idle']); self.assertEqual(record['slot_cleanup_elapsed_s'], 7.)
            self.assertEqual(record['attempt_elapsed_including_cleanup_s'], 10.)
            self.assertEqual(row, {'task_id': 'pilot-001', 'condition': 'candidate', 'elapsed_s': 5.})

    def test_failed_cleanup_is_retained_and_raised_without_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory); row = {'task_id': 'pilot-001', 'condition': 'baseline'}
            with patch.object(paired, 'wait_idle', side_effect=RuntimeError('still busy')) as wait:
                with patch.object(paired.time, 'monotonic', side_effect=[3., 63.]):
                    with self.assertRaisesRegex(RuntimeError, 'still busy'):
                        paired.accounted_cleanup(destination, row, 0., 60)
            self.assertEqual(wait.call_count, 1)
            record = json.loads((destination / 'slot-cleanup.jsonl').read_text())
            self.assertFalse(record['idle']); self.assertEqual(record['error'], 'still busy')
            self.assertEqual(record['slot_cleanup_elapsed_s'], 60.)
            self.assertEqual(record['attempt_elapsed_including_cleanup_s'], 63.)

    def test_http_status_timeout_is_clipped_to_the_remaining_cleanup_budget(self):
        with patch.object(paired.time, 'monotonic', side_effect=[0., 58.]):
            with patch.object(paired, 'read_slots', return_value=[{'is_processing': False}]) as read:
                paired.wait_idle(60, request_timeout=5)
        read.assert_called_once_with(2.)
        with patch.object(paired.time, 'monotonic', side_effect=[0., 0., 61.]):
            with patch.object(paired, 'read_slots', return_value=[{'is_processing': True}]) as read:
                with self.assertRaisesRegex(RuntimeError, 'bounded cleanup'):
                    paired.wait_idle(60, request_timeout=5)
        read.assert_called_once_with(5)

    def test_frozen_cleanup_duration_and_accounting_must_match_the_study(self):
        spec = paired.Study({}, (2315, 2316), Path('/plan'), slot_cleanup_seconds=60, record_slot_cleanup=True)
        args = SimpleNamespace(work=Path('/unused'), conditions={}, cache_policy='within-session')
        base = {'intake_commitment': 'same', 'source_hashes': {}, 'plan_sha256': 'same',
                'conditions': {}, 'cache_policy': 'within-session'}
        with patch.object(intake, 'load_prepared'), patch.object(intake, 'verify_source'), patch.object(intake, 'commitment', return_value='same'):
            with patch.object(paired, 'sources', return_value={}), patch.object(paired.shared, 'sha', return_value='same'):
                for policy in ({'slot_cleanup_seconds': 10, 'slot_cleanup_accounting': 'separate-ledger-v1'},
                               {'slot_cleanup_seconds': 60}):
                    with self.subTest(policy=policy), self.assertRaisesRegex(RuntimeError, 'cleanup or accounting'):
                        paired.verify(args, {**base, **policy}, spec)

    def test_poll_sleep_cannot_extend_the_remaining_cleanup_budget(self):
        with patch.object(paired.time, 'monotonic', side_effect=[0., 0., 59.95, 60.01]):
            with patch.object(paired, 'read_slots', return_value=[{'is_processing': True}]) as read:
                with patch.object(paired.time, 'sleep') as sleep:
                    with self.assertRaisesRegex(RuntimeError, 'bounded cleanup'):
                        paired.wait_idle(60, request_timeout=5)
        self.assertEqual(read.call_count, 1)
        self.assertEqual(sleep.call_count, 1)
        self.assertAlmostEqual(sleep.call_args.args[0], .05)

    def test_collection_retains_failed_attempt_and_stops_before_another_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory); args = SimpleNamespace(work=work, seed=2315)
            paired.shared.new_json(work / 'campaign-manifest.json', {'cpu_directory': directory, 'slot_cleanup_seconds': 60})
            spec = paired.Study({'baseline': {}, 'candidate': {}}, (2315, 2316), Path('/plan'), slot_cleanup_seconds=60, record_slot_cleanup=True)
            row = {'task_id': 'pilot-001', 'condition': 'baseline'}
            with patch.object(paired, 'verify'), patch.object(intake, 'load_prepared', return_value=({}, {'tasks': [{'id': 'pilot-001'}]})):
                with patch.object(paired, 'wait_idle'), patch.object(paired.shared, 'invoke', return_value=(row, {})) as invoke:
                    with patch.object(paired, 'accounted_cleanup', side_effect=RuntimeError('cleanup failed')):
                        with self.assertRaisesRegex(RuntimeError, 'cleanup failed'):
                            paired.collect(args, spec)
            self.assertEqual(invoke.call_count, 1)
            self.assertEqual(json.loads((work / 'live/2315/sessions.jsonl').read_text()), row)
            progress = paired.shared.load(work / 'progress.json')
            self.assertEqual((progress['phase'], progress['completed']), ('stopped', 1))


if __name__ == '__main__': unittest.main()
