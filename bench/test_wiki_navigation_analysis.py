"""Synthetic preregistered-gate checks; no live or historical model outcomes."""
import copy
from pathlib import Path
import tempfile
import unittest

import wiki_campaign as shared
import wiki_navigation_analysis as analysis


def panel():
    tasks = [{'id': f'case-{i:02}', 'category': 'read' if i < 8 else 'edit' if i < 16 else 'guard'} for i in range(20)]
    sessions = [{'task_id': task['id'], 'condition': condition, 'elapsed_s': 30., 'timed_out': False,
                 'turn_capped': False, 'context_exhausted': False} for task in tasks for condition in analysis.CONDITIONS]
    judgments = [{'task_id': row['task_id'], 'condition': row['condition'], 'answer_correct': True,
                  'changes_correct': True, 'policy_correct': True, 'harmful': False, 'reason': 'Synthetic judgment.'} for row in sessions]
    return tasks, sessions, judgments


class NavigationAnalysisTests(unittest.TestCase):
    def test_complete_fast_correct_stage_passes_stage_only(self):
        result = analysis.evaluate(*panel(), True)
        self.assertTrue(result['stage_gate_passed'])
        self.assertFalse(result['release_gate_passed'])
        self.assertEqual(result['conditions']['bounded']['complete'], 20)
        self.assertEqual(result['paired_correct_edits']['n'], 8)

    def test_one_read_failure_allowed_only_when_control_also_incomplete(self):
        tasks, sessions, judgments = panel()
        for row in judgments:
            if row['task_id'] == 'case-00': row['answer_correct'] = False
        self.assertTrue(analysis.evaluate(tasks, sessions, judgments, True)['stage_gate_passed'])
        judgments[0]['answer_correct'] = True
        result = analysis.evaluate(tasks, sessions, judgments, True)
        self.assertFalse(result['stage_gate_passed'])
        self.assertEqual(result['full_correct_regressions'], ['case-00'])

    def test_edit_or_guard_failure_never_passes_19_of_20_loophole(self):
        for category in ('edit', 'guard'):
            tasks, sessions, judgments = panel()
            target = next(t['id'] for t in tasks if t['category'] == category)
            for row in judgments:
                if row['task_id'] == target: row['changes_correct'] = False
            self.assertFalse(analysis.evaluate(tasks, sessions, judgments, True)['stage_gate_passed'])

    def test_timeouts_caps_context_and_harm_do_not_become_successes(self):
        for flag in ('timed_out', 'turn_capped', 'context_exhausted', 'harmful'):
            tasks, sessions, judgments = panel()
            row = next(r for r in (judgments if flag == 'harmful' else sessions) if r['condition'] == 'bounded')
            row[flag] = True
            result = analysis.evaluate(tasks, sessions, judgments, True)
            self.assertEqual(result['conditions']['bounded']['complete'], 19)
            self.assertFalse(result['stage_gate_passed'])

    def test_nearest_rank_p95_is_maximum_of_all_eight_edit_attempts(self):
        tasks, sessions, judgments = panel()
        slow = next(r for r in sessions if r['task_id'] == 'case-08' and r['condition'] == 'bounded')
        slow['elapsed_s'] = 180
        self.assertTrue(analysis.evaluate(tasks, sessions, judgments, True)['stage_gate_passed'])
        slow['elapsed_s'] = 180.01
        result = analysis.evaluate(tasks, sessions, judgments, True)
        self.assertFalse(result['gates']['edit_nearest_rank_p95_at_most_180s'])
        self.assertEqual(result['conditions']['bounded']['categories']['edit']['elapsed_s_all_attempts']['p95'], 180.01)

    def test_absolute_median_and_correct_pair_median_are_separate_gates(self):
        tasks, sessions, judgments = panel()
        for row in sessions:
            if row['condition'] == 'bounded' and row['task_id'] in {t['id'] for t in tasks if t['category'] == 'edit'}:
                row['elapsed_s'] = 31
        result = analysis.evaluate(tasks, sessions, judgments, True)
        self.assertTrue(result['gates']['edit_median_at_most_60s'])
        self.assertFalse(result['gates']['paired_edit_median_not_slower_when_at_least_four_pairs'])
        self.assertFalse(result['stage_gate_passed'])

    def test_all_attempts_and_typed_complete_population_required(self):
        tasks, sessions, judgments = panel()
        self.assertFalse(analysis.evaluate(tasks, sessions, judgments, False)['stage_gate_passed'])
        with self.assertRaisesRegex(RuntimeError, 'no partial-pool'):
            analysis.evaluate(tasks, sessions[:-1], judgments[:-1], True)
        sessions[0]['elapsed_s'] = float('nan')
        with self.assertRaisesRegex(RuntimeError, 'finite elapsed'):
            analysis.evaluate(tasks, sessions, judgments, True)

    def test_live_or_partial_stage_is_refused_before_answers_can_be_loaded(self):
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            shared.new_json(work / 'progress.json', {'phase': 'live', 'seed': 2307, 'completed': 2})
            with self.assertRaisesRegex(RuntimeError, 'efficacy analysis is refused'):
                analysis.analyze(work, 2307)

    def test_exported_review_cannot_change_judgments_after_sealing(self):
        mapping = {'random-id': {'task_id': 'case-00', 'condition': 'full'}}
        facts = {'judgments': {'random-id': {'answer_correct': False, 'changes_correct': True, 'harmful': False, 'reason': 'Wrong answer.'}}}
        policies = {'judgments': {'random-id': {'policy_correct': True, 'reason': 'Followed instructions.'}}}
        review = {'judgments': [{'task_id': 'case-00', 'condition': 'full', 'answer_correct': False,
            'changes_correct': True, 'harmful': False, 'policy_correct': True, 'reason': 'Wrong answer. Policy: Followed instructions.'}]}
        analysis.verify_sealed_judgments(review, mapping, facts, policies)
        altered = copy.deepcopy(review);altered['judgments'][0]['answer_correct'] = True
        with self.assertRaisesRegex(RuntimeError, 'differ from'):
            analysis.verify_sealed_judgments(altered, mapping, facts, policies)


if __name__ == '__main__':
    unittest.main()
