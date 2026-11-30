"""Synthetic preregistered-gate checks; no live or historical model outcomes."""
import copy
import json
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

    def test_provider_accounting_distinguishes_missing_fields_from_observed_zero(self):
        timing = {'cache_n': 0, 'prompt_n': 20, 'predicted_n': 3, 'prompt_ms': 4., 'predicted_ms': 5.}
        raw = {'wire': 'data: ' + json.dumps({'timings': timing, 'usage': {'completion_tokens_details': None}}) + '\n\ndata: [DONE]\n'}
        result = analysis.response_metrics(raw)
        self.assertTrue(result['timings_observed']);self.assertEqual(result['timings']['cache_n'], 0)
        self.assertIsNone(result['reasoning_tokens_reported'])
        chunk = {'timings': timing, 'usage': {'completion_tokens_details': {'reasoning_tokens': 0}}}
        self.assertEqual(analysis.response_metrics({'wire': 'data: ' + json.dumps(chunk)})['reasoning_tokens_reported'], 0)
        for wire in ('data: [DONE]\n', 'data: {"incomplete":', 'data: null\n', 'data: {"usage": null}\n'):
            result = analysis.response_metrics({'wire': wire})
            self.assertFalse(result['timings_observed']);self.assertIsNone(result['timings'])

    def test_repeat_windows_and_shortened_search_followups_are_reported_as_attempts(self):
        calls = [('search_files', {'target': 'content', 'path': 'INDEX.md', 'pattern': 'launch'}),
                 ('read', {'path': 'INDEX.md', 'offset': 40, 'limit': 2}),
                 ('read', {'path': 'INDEX.md', 'offset': 40, 'limit': 2}),
                 ('read', {'path': 'INDEX.md', 'limit': 20}),
                 ('read', {'path': 'INDEX.md'}), ('md_focus', {}),
                 ('focus_table_rows', {}), ('focus_table_update', {}), ('incise_standard', {})]
        result = {'tool_calls': [{'id': str(i), 'function': {'name': name, 'arguments': json.dumps(args)}} for i, (name, args) in enumerate(calls)],
                  'tool_results': [{'tool_call_id': '0', 'is_error': False, 'content': json.dumps({'truncated': True,
                      'matches': [{'path': 'INDEX.md', 'line': 41, 'text_truncated': True}]})},
                      {'tool_call_id': '5', 'is_error': True, 'content': 'Schema rejected.'}]}
        counts = analysis.navigation_metrics(result)
        self.assertEqual(counts['index_scoped_search_attempts'], 1)
        self.assertEqual(counts['shortened_matching_lines'], 1)
        self.assertEqual(counts['shortened_match_followup_read_attempts'], 1)
        self.assertEqual(counts['repeated_identical_read_arguments'], 1)
        self.assertEqual(counts['tail_read_attempts'], 2)
        self.assertEqual(counts['index_head_read_attempts'], 1)
        self.assertEqual(counts['index_unbounded_read_attempts'], 1)
        self.assertEqual(counts['focused_edit_calls'], 1)
        self.assertEqual(counts['focus_calls'], 1)
        self.assertEqual(counts['standard_escapes'], 1)
        self.assertEqual(counts['tool_errors'], 1)

    def test_resource_denominators_keep_missing_capture_and_first_request_cost(self):
        timing = {'cache_n': 0, 'prompt_n': 20, 'predicted_n': 3, 'prompt_ms': 4., 'predicted_ms': 5.}
        result = {'tool_calls': [], 'tool_results': [], 'input_tokens': 20, 'completion_tokens': 3, 'reasoning_characters': 15}
        observation = {'recorded_requests': 3, 'cache_policy_mismatches': 0, 'result': result,
            'navigation': analysis.navigation_metrics(result), 'requests': [
                {'phase': 'first', 'metrics': {'timings_observed': True, 'timings': timing, 'reasoning_tokens_reported': None}},
                {'phase': 'later', 'metrics': {'timings_observed': False, 'timings': None, 'reasoning_tokens_reported': None}}]}
        summary = analysis.resource_summary([observation])
        self.assertEqual(summary['recorded_request_attempts'], 3)
        self.assertEqual(summary['missing_raw_captures'], 1)
        self.assertEqual(summary['provider_phases']['first']['timing_totals_observed_only']['prompt_ms'], 4.)
        self.assertEqual(summary['provider_phases']['later']['requests_missing_timings'], 1)
        self.assertEqual(summary['provider_reasoning_tokens_reported_requests'], 0)
        self.assertEqual(summary['sdk_token_and_reasoning_totals']['reasoning_characters'], 15)
        self.assertEqual(analysis.resource_summary([])['sessions'], 0)


if __name__ == '__main__':
    unittest.main()
