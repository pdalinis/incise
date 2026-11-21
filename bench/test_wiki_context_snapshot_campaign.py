import json
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest

import wiki_context_snapshot_campaign as campaign
import wiki_pilot as intake


class SnapshotContextTests(unittest.TestCase):
    def fixture(self):
        temp = tempfile.TemporaryDirectory(prefix='incise-context-source-test-')
        self.addCleanup(temp.cleanup)
        root = Path(temp.name); source = root / 'source'; source.mkdir()
        (source / 'note.md').write_text('# Note\n\nOriginal source.\n')
        pack = {'schema_version': 1, 'stamp_date': '2026-11-21', 'files': ['note.md'], 'tasks': [{
            'id': 'pilot-001', 'category': 'read', 'provenance': 'authored-from-real-documents',
            'prompt': 'Read the note.', 'inputs': ['note.md'], 'expected_files': {}, 'reviewed': True,
            'rubric': {'reference': 'Original source.', 'requirements': ['Answer from the note.']}}]}
        tasks = root / 'tasks.json'; tasks.write_text(json.dumps(pack))
        previous = root / 'previous'; intake.prepare(source, tasks, previous)
        return root, source, previous

    def restore(self, root):
        if not root.exists(): return
        root.chmod(0o700)
        for path in root.rglob('*'):
            path.chmod(0o700 if path.is_dir() else 0o600)

    def test_live_upstream_drift_does_not_replace_any_sealed_original_byte(self):
        root, live, previous = self.fixture()
        # Simulate an external change to the existing prose paragraph.
        (live / 'note.md').write_text('# Note\n\nUpdated live source.\n')
        work = root / 'successor'
        archive, manifest, _ = campaign.archive_source(previous, work)
        self.addCleanup(self.restore, archive)
        self.assertEqual((archive / 'note.md').read_bytes(), (previous / 'snapshot/note.md').read_bytes())
        self.assertNotEqual((archive / 'note.md').read_bytes(), (live / 'note.md').read_bytes())
        self.assertFalse(stat.S_IMODE(archive.stat().st_mode) & 0o222)
        self.assertFalse(stat.S_IMODE((archive / 'note.md').stat().st_mode) & 0o222)
        intake.prepare(archive, previous / 'tasks.json', work)
        self.assertEqual(intake.commitment(work)['snapshot_commitment'], manifest['snapshot_digest'])
        self.assertEqual(intake.load_prepared(work)[1], intake.load_prepared(previous)[1])
        # Working copies remain writable even though archive files are read-only.
        self.assertTrue(stat.S_IMODE((work / 'snapshot/note.md').stat().st_mode) & stat.S_IWUSR)

    def test_modified_sealed_snapshot_and_archive_reuse_refuse(self):
        root, _, previous = self.fixture(); work = root / 'successor'
        archive, _, _ = campaign.archive_source(previous, work)
        self.addCleanup(self.restore, archive)
        with self.assertRaisesRegex(RuntimeError, 'replace or reuse'):
            campaign.archive_source(previous, work)
        (previous / 'snapshot/note.md').write_text('# Note\n\nCorrupted frozen source.\n')
        with self.assertRaises(intake.PilotError):
            campaign.archive_source(previous, root / 'other')
        self.assertFalse((root / 'other-source').exists())

    def test_successor_has_new_seeds_and_explicitly_pinned_source_policy(self):
        args = SimpleNamespace(conditions={}, control_package=Path('/old/index.ts'), package=Path('/new/index.ts'))
        spec = campaign.study(args)
        self.assertEqual(spec.seeds, (2313, 2314))
        self.assertEqual(spec.plan, campaign.PLAN)
        self.assertIn('bench/wiki_context_snapshot_campaign.py', spec.additional_sources)
        self.assertIn('bench/LFM3_WIKI_CONTEXT_V1_PLAN.md', spec.additional_sources)


if __name__ == '__main__': unittest.main()
