"""Synthetic terminal/seal guards; never use an actual campaign as test data."""
import copy
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wiki_context_analysis as loader


class LoaderGuardTests(unittest.TestCase):
    def test_all_entrypoints_refuse_live_before_any_other_data_is_loaded(self):
        args = SimpleNamespace(work=Path('/private/tmp/synthetic-loader-guard'), seed=2315)
        def load(path):
            if path == args.work / 'progress.json':
                return {'phase': 'live', 'completed': 39, 'total': 40, 'seed': args.seed}
            self.fail('A guarded entry point tried to load outcome or review evidence')
        entries = (
            lambda: loader.require_terminal(args.work, args.seed),
            lambda: loader.frozen_identity(args, {}),
            lambda: loader.verify(args, Path('/private/tmp/nonexistent-public-preflight.json')),
            lambda: loader.check_proof(args, Path('/private/tmp/nonexistent-proof.json')),
            lambda: loader.sealed_review(args.work, args.seed),
            lambda: loader.analyze(args, Path('/private/tmp/nonexistent-proof.json')))
        for entry in entries:
            with patch.object(loader.shared, 'load', side_effect=load) as mocked:
                with self.assertRaisesRegex(RuntimeError, 'no live or partial'):
                    entry()
                self.assertEqual(mocked.call_count, 1)

    def test_only_complete_first_stage_is_accepted(self):
        work = Path('/private/tmp/synthetic-loader-guard')
        good = {'phase': 'awaiting_blinded_review', 'completed': 40, 'total': 40, 'seed': 2315}
        for field, value in (('phase', 'stopped'), ('completed', 39), ('total', 41), ('seed', 2316)):
            with patch.object(loader.shared, 'load', return_value={**good, field: value}):
                with self.assertRaises(RuntimeError): loader.require_terminal(work, 2315)
        with patch.object(loader.shared, 'load', return_value=good):
            loader.require_terminal(work, 2315)
            with self.assertRaises(RuntimeError): loader.require_terminal(work, 2316)

    def check_proof(self, change_proof=None, change_files=None, sources=None):
        args = SimpleNamespace(work=Path('/private/tmp/synthetic-loader-proof'), seed=2315)
        original = {'sessions.jsonl': 'session-digest', 'slot-cleanup.jsonl': 'cleanup-digest'}
        proof = {'schema_version': 1, 'seed': args.seed, 'work': str(args.work),
                 'sessions': 40, 'cleanup_records': 40, 'analysis_sources': {},
                 'campaign_sha256': 'digest', 'preflight_path': '/private/tmp/synthetic-preflight.json',
                 'preflight_sha256': 'digest', 'stage_files': original}
        if change_proof: change_proof(proof)
        current = copy.deepcopy(original)
        if change_files: change_files(current)
        with (patch.object(loader, 'require_terminal'),
              patch.object(loader.shared, 'load', return_value=proof),
              patch.object(loader.shared, 'sha', return_value='digest'),
              patch.object(loader, 'analysis_sources', return_value=sources or {}),
              patch.object(loader, 'stage_files', return_value=current),
              patch.object(loader, 'frozen_identity') as frozen):
            result = loader.check_proof(args, Path('/private/tmp/synthetic-proof.json'))
            frozen.assert_called_once()
            return result

    def test_proof_allows_only_the_new_review_file(self):
        self.check_proof(change_files=lambda files: files.update({'review.json': 'new-review-digest'}))
        for mutate in (
                lambda files: files.update({'extra.json': 'unrecognized'}),
                lambda files: files.update({'sessions.jsonl': 'changed'}),
                lambda files: files.pop('slot-cleanup.jsonl')):
            with self.assertRaisesRegex(RuntimeError, 'evidence changed'):
                self.check_proof(change_files=mutate)

    def test_proof_is_bound_to_complete_population_and_analysis_code(self):
        for field, value in (('sessions', 39), ('cleanup_records', 39), ('seed', 2316),
                             ('campaign_sha256', 'changed'), ('preflight_sha256', 'changed')):
            with self.assertRaisesRegex(RuntimeError, 'commitment changed'):
                self.check_proof(change_proof=lambda proof: proof.update({field: value}))
        with self.assertRaisesRegex(RuntimeError, 'commitment changed'):
            self.check_proof(sources={'synthetic-analysis.py': 'changed-code'})


if __name__ == '__main__': unittest.main()
