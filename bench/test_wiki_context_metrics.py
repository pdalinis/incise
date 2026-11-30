"""Synthetic event counters only; no model-outcome inputs."""
import json
import unittest

import wiki_context_metrics as metrics


def events(rows):
    calls, outcomes = [], []
    for index, (name, arguments, error, content) in enumerate(rows):
        calls.append({'id': str(index), 'function': {'name': name, 'arguments': json.dumps(arguments)}})
        if error is not None:
            outcomes.append({'tool_call_id': str(index), 'is_error': error, 'content': content})
    return {'tool_calls': calls, 'tool_results': outcomes}


class WorkflowMetricTests(unittest.TestCase):
    def test_select_and_read_are_never_counted_as_mutations(self):
        result = events([
            ('md_focus', {'kind': 'list', 'path': 'sample.md'}, False, metrics.PENDING_CHOICE),
            ('focus_select', {'candidate': 'target_1_2'}, False, 'Selected list.'),
            ('focus_table_rows', {}, False, '{}'),
            ('focus_list_append', {'text': 'new'}, False, 'Added item.'),
            ('focus_list_check', {'checked': True}, True, 'No match.'),
            ('focus_section_append', {'text': 'new'}, None, ''),
            ('focus_unknown', {}, True, 'Unknown tool.'),
        ])
        observed = metrics.workflow_metrics(result, {})
        expected = {'target_selection_calls': 1, 'target_selection_successes': 1,
                    'focused_read_calls': 1, 'focused_mutation_attempts': 3,
                    'focused_mutation_success_returns': 1, 'focused_mutation_error_returns': 1,
                    'focused_mutation_missing_returns': 1, 'unknown_focus_calls': 1,
                    'focused_edit_calls': 3, 'pending_choice_returns': 1}
        self.assertEqual({key: observed[key] for key in expected}, expected)

    def test_complete_bodies_are_compared_without_turning_delivery_into_policy_success(self):
        bodies = {'AGENTS.md': 'Root rules.\n', 'domain/AGENTS.md': 'Domain rules.\n'}
        entries = [{'path': path, 'text': text} for path, text in bodies.items()]
        result = events([
            ('md_focus', {}, False, metrics.CONTEXT_PREFIX + json.dumps(entries) + '\n\nSelected list.'),
            ('focus_select', {}, False, metrics.CONTEXT_PREFIX + '[]\n\nSelected table.'),
            ('md_focus', {}, False, metrics.CONTEXT_PREFIX + json.dumps([{'path': 'AGENTS.md', 'text': 'Different'}])),
            ('md_focus', {}, False, metrics.CONTEXT_PREFIX + json.dumps([{'path': 'AGENTS.md', 'hash': 'digest-only'}])),
            ('md_focus', {}, False, metrics.CONTEXT_PREFIX + '{broken'),
            ('md_focus', {}, True, metrics.CONTEXT_PREFIX + json.dumps(entries)),
        ])
        observed = metrics.workflow_metrics(result, bodies)
        expected = {'instruction_context_returns': 5, 'explicit_empty_instruction_context_returns': 1,
                    'instruction_bodies_delivered': 3, 'domain_instruction_bodies_delivered': 1,
                    'instruction_bodies_matching_snapshot': 2, 'instruction_bodies_not_matching_snapshot': 1,
                    'malformed_instruction_context_returns': 2}
        self.assertEqual({key: observed[key] for key in expected}, expected)
        self.assertNotIn('policy_correct', observed)

    def test_refusal_counts_require_explicit_errors_and_repeated_focus_uses_arguments(self):
        result = events([
            ('md_focus', {'kind': 'list', 'path': 'sample.md'}, True, 'Focus does not identify one target.'),
            ('md_focus', {'path': 'sample.md', 'kind': 'list'}, False, 'Selected list.'),
            ('focus_list_append', {}, True, metrics.LIST_MARKER_REFUSAL),
            ('focus_list_append', {}, False, metrics.LIST_MARKER_REFUSAL),
            ('incise_standard', {}, False, 'Standard tools enabled.'),
            ('edit', {}, False, 'Edited.'), ('write', {}, False, 'Created.'), ('date', {}, False, '2026-11-21'),
        ])
        observed = metrics.workflow_metrics(result, {})
        expected = {'ambiguous_focus_refusals': 1, 'repeated_focus_arguments': 1,
                    'list_marker_refusals': 1, 'standard_escapes': 1,
                    'native_edit_attempts': 1, 'native_create_attempts': 1, 'date_calls': 1}
        self.assertEqual({key: observed[key] for key in expected}, expected)

    def test_duplicate_result_ids_cannot_silently_replace_evidence(self):
        result = events([('focus_list_append', {}, False, 'Added.')])
        result['tool_results'].append({**result['tool_results'][0], 'is_error': True})
        with self.assertRaisesRegex(RuntimeError, 'Duplicate'):
            metrics.workflow_metrics(result, {})


if __name__ == '__main__': unittest.main()
