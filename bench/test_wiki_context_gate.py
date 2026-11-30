"""Synthetic-only checks; no model-outcome inputs."""
import copy
import unittest

import wiki_context_gate as analysis


def panel():
    tasks = [{'id': f'case-{index:02}', 'category': 'read' if index < 8 else 'edit' if index < 16 else 'guard'}
             for index in range(20)]
    sessions = [{'task_id': task['id'], 'condition': arm, 'elapsed_s': 30.,
                 'timed_out': False, 'turn_capped': False, 'context_exhausted': False}
                for task in tasks for arm in analysis.CONDITIONS]
    cleanup = [{'task_id': row['task_id'], 'condition': row['condition'], 'idle': True,
                'slot_cleanup_elapsed_s': .2, 'attempt_elapsed_including_cleanup_s': 32.}
               for row in sessions]
    judgments = [{'task_id': row['task_id'], 'condition': row['condition'], 'answer_correct': True,
                  'changes_correct': True, 'policy_correct': True, 'harmful': False,
                  'reason': 'Synthetic judgment.'} for row in sessions]
    return tasks, sessions, cleanup, judgments


class CleanupGateTests(unittest.TestCase):
    def test_complete_panel_passes_stage_only_and_preserves_original_rows(self):
        tasks, sessions, cleanup, judgments = panel()
        before = copy.deepcopy((tasks, sessions, cleanup, judgments))
        result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
        self.assertTrue(result['stage_gate_passed'])
        self.assertFalse(result['release_gate_passed'])
        self.assertEqual((tasks, sessions, cleanup, judgments), before)
        self.assertEqual(set(result['conditions']), {'baseline', 'candidate'})
        self.assertEqual(result['cleanup_records'], 40)
        self.assertEqual(result['speed_gate_time_basis'], 'attempt_elapsed_including_cleanup_s')
        self.assertEqual(result['paired_correct_edits']['n'], 8)
        times = result['conditions']['candidate']['timing_components']['edit']
        self.assertEqual(times['session_elapsed_s']['median'], 30.)
        self.assertEqual(times['slot_cleanup_elapsed_s']['median'], .2)
        self.assertEqual(times['attempt_elapsed_including_cleanup_s']['median'], 32.)

    def test_inclusive_median_and_p95_cannot_be_replaced_with_shorter_sdk_times(self):
        for field, value, gate in (
                ('all-edits', 60.001, 'edit_median_at_most_60s'),
                ('one-edit', 180.001, 'edit_nearest_rank_p95_at_most_180s')):
            tasks, sessions, cleanup, judgments = panel()
            for row in cleanup:
                if row['condition'] == 'candidate' and (
                        row['task_id'] in {task['id'] for task in tasks if task['category'] == 'edit'}
                        if field == 'all-edits' else row['task_id'] == 'case-08'):
                    row['attempt_elapsed_including_cleanup_s'] = value
            result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
            self.assertFalse(result['gates'][gate])
            self.assertFalse(result['stage_gate_passed'])
            self.assertEqual(result['conditions']['candidate']['timing_components']['edit']['session_elapsed_s']['median'], 30.)

    def test_paired_speed_uses_identical_complete_population_and_inclusive_times(self):
        tasks, sessions, cleanup, judgments = panel()
        for row in cleanup:
            if row['condition'] == 'candidate': row['attempt_elapsed_including_cleanup_s'] = 33.
        result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
        self.assertFalse(result['gates']['paired_edit_median_not_slower_when_at_least_four_pairs'])
        self.assertTrue(result['relative_speed_claim_eligible'])
        for row in judgments:
            if row['task_id'] in {f'case-{index:02}' for index in range(8, 13)}:
                row['answer_correct'] = False
        result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
        self.assertEqual(result['paired_correct_edits']['n'], 3)
        self.assertFalse(result['relative_speed_claim_eligible'])
        self.assertTrue(result['gates']['paired_edit_median_not_slower_when_at_least_four_pairs'])
        self.assertFalse(result['stage_gate_passed'])

    def test_baseline_correct_regressions_and_edit_guard_completeness_survive_mapping(self):
        for task_id in ('case-00', 'case-08', 'case-16'):
            tasks, sessions, cleanup, judgments = panel()
            next(row for row in judgments if row['task_id'] == task_id and row['condition'] == 'candidate')['changes_correct'] = False
            result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
            self.assertEqual(result['baseline_correct_regressions'], [task_id])
            self.assertFalse(result['gates']['no_baseline_correct_regression'])
            self.assertFalse(result['stage_gate_passed'])

    def test_budget_flags_and_harm_are_never_hidden_by_successful_cleanup(self):
        for flag in ('timed_out', 'turn_capped', 'context_exhausted', 'harmful'):
            tasks, sessions, cleanup, judgments = panel()
            rows = judgments if flag == 'harmful' else sessions
            next(row for row in rows if row['condition'] == 'candidate')[flag] = True
            result = analysis.evaluate(tasks, sessions, cleanup, judgments, True)
            self.assertFalse(result['stage_gate_passed'])
            self.assertEqual(result['conditions']['candidate']['complete'], 19)

    def test_missing_duplicate_or_unpaired_population_refuses(self):
        _, sessions, cleanup, _ = panel()
        for altered in (cleanup[:-1], cleanup + [copy.deepcopy(cleanup[0])],
                        [copy.deepcopy(cleanup[0]), *cleanup[1:-1], copy.deepcopy(cleanup[0])]):
            with self.assertRaises(RuntimeError):
                analysis.inclusive_sessions(sessions, altered)
        for altered in (sessions[:-1], [copy.deepcopy(sessions[0]), *sessions[1:-1], copy.deepcopy(sessions[0])]):
            with self.assertRaises(RuntimeError):
                analysis.inclusive_sessions(altered, cleanup)
        altered = copy.deepcopy(cleanup); altered[0]['task_id'] = 'unknown'
        with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, altered)
        altered = copy.deepcopy(cleanup); altered[0]['condition'] = 'bounded'
        with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, altered)

    def test_failed_cleanup_or_nonboolean_idle_refuses(self):
        _, sessions, cleanup, _ = panel()
        for idle in (False, None, 1, 'true'):
            altered = copy.deepcopy(cleanup); altered[0]['idle'] = idle
            with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, altered)
        altered = copy.deepcopy(cleanup); altered[0]['error'] = 'Synthetic timeout'
        with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, altered)

    def test_all_time_components_require_finite_nonnegative_numbers(self):
        for field in ('elapsed_s', 'slot_cleanup_elapsed_s', 'attempt_elapsed_including_cleanup_s'):
            for value in (None, True, '30', -1., float('inf'), float('nan')):
                _, sessions, cleanup, _ = panel()
                (sessions if field == 'elapsed_s' else cleanup)[0][field] = value
                with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, cleanup)

    def test_inclusive_time_cannot_be_shorter_than_session_or_cleanup(self):
        for values in ((29., .2), (32., 33.)):
            _, sessions, cleanup, _ = panel()
            cleanup[0]['attempt_elapsed_including_cleanup_s'], cleanup[0]['slot_cleanup_elapsed_s'] = values
            with self.assertRaises(RuntimeError): analysis.inclusive_sessions(sessions, cleanup)

    def test_invalid_evidence_never_becomes_a_positive_qualification(self):
        result = analysis.evaluate(*panel(), False)
        self.assertFalse(result['stage_gate_passed'])
        self.assertFalse(result['release_gate_passed'])


if __name__ == '__main__': unittest.main()
