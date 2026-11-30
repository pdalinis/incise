"""Context-workflow counters. These are observations, never policy grades."""
import json

import wiki_navigation_analysis as navigation


FOCUS_MUTATIONS = frozenset('focus_' + name for name in (
    'list_append', 'list_remove', 'list_check',
    'table_update', 'table_delete', 'table_add', 'table_realign',
    'frontmatter_string', 'frontmatter_integer', 'frontmatter_boolean',
    'frontmatter_clear', 'frontmatter_delete',
    'section_append', 'section_rename', 'section_insert', 'section_replace',
    'section_delete', 'section_level'))
CONTEXT_PREFIX = ('Applicable project instructions for this target '
                  '(root to target directory; [] means none inside this project; '
                  'host-loaded ancestor instructions still apply):\n')
LIST_MARKER_REFUSAL = 'List text starts with a Markdown list or checkbox marker.'
PENDING_CHOICE = 'No target selected. Call focus_select once with the candidate matching the original request.'


def workflow_metrics(result, instruction_texts):
    """Count source-checked deliveries, attempts and explicit success/error returns.

    Exact bodies delivered by a tool are evidence available to policy review.
    These counters do not assert that the model used them, that they arrived
    before a particular generation, or that a successful tool changed bytes.
    """
    counts = navigation.navigation_metrics(result)
    names = ('target_selection_calls', 'target_selection_successes',
             'focused_read_calls', 'focused_mutation_attempts',
             'focused_mutation_success_returns', 'focused_mutation_error_returns',
             'focused_mutation_missing_returns', 'unknown_focus_calls',
             'pending_choice_returns', 'ambiguous_focus_refusals',
             'list_marker_refusals', 'repeated_focus_arguments',
             'instruction_context_returns', 'explicit_empty_instruction_context_returns',
             'instruction_bodies_delivered', 'domain_instruction_bodies_delivered',
             'instruction_bodies_matching_snapshot', 'instruction_bodies_not_matching_snapshot',
             'malformed_instruction_context_returns', 'native_edit_attempts',
             'native_create_attempts', 'date_calls')
    counts.update(dict.fromkeys(names, 0))
    outcomes = {}
    for outcome in result['tool_results']:
        identifier = outcome['tool_call_id']
        if identifier in outcomes:
            raise RuntimeError('Duplicate tool-result ID; do not silently replace evidence')
        outcomes[identifier] = outcome
    seen_focus = set()
    for call in result['tool_calls']:
        function = call['function']
        name = function['name']
        outcome = outcomes.get(call['id'], {})
        content = outcome.get('content', '')
        if not isinstance(content, str):
            raise RuntimeError('Tool-result content must retain its text representation')
        counts['target_selection_calls'] += name == 'focus_select'
        counts['target_selection_successes'] += name == 'focus_select' and outcome.get('is_error') is False
        counts['focused_read_calls'] += name == 'focus_table_rows'
        mutation = name in FOCUS_MUTATIONS
        counts['focused_mutation_attempts'] += mutation
        counts['focused_mutation_success_returns'] += mutation and outcome.get('is_error') is False
        counts['focused_mutation_error_returns'] += mutation and outcome.get('is_error') is True
        counts['focused_mutation_missing_returns'] += mutation and type(outcome.get('is_error')) is not bool
        counts['unknown_focus_calls'] += name.startswith('focus_') and name not in FOCUS_MUTATIONS | {'focus_select', 'focus_table_rows'}
        counts['pending_choice_returns'] += name == 'md_focus' and outcome.get('is_error') is False and PENDING_CHOICE in content
        counts['ambiguous_focus_refusals'] += name == 'md_focus' and outcome.get('is_error') is True and 'Focus does not identify one target.' in content
        counts['list_marker_refusals'] += outcome.get('is_error') is True and LIST_MARKER_REFUSAL in content
        counts['native_edit_attempts'] += name == 'edit'
        counts['native_create_attempts'] += name == 'write'
        counts['date_calls'] += name == 'date'
        if name == 'md_focus':
            try:
                arguments = json.loads(function['arguments'])
                signature = json.dumps(arguments, sort_keys=True)
            except (TypeError, ValueError):
                signature = function['arguments']
            if isinstance(signature, str):
                counts['repeated_focus_arguments'] += signature in seen_focus
                seen_focus.add(signature)
        if outcome.get('is_error') is False and content.startswith(CONTEXT_PREFIX):
            counts['instruction_context_returns'] += 1
            try:
                entries, _ = json.JSONDecoder().raw_decode(content[len(CONTEXT_PREFIX):])
            except ValueError:
                entries = None
            if (not isinstance(entries, list) or any(not isinstance(entry, dict) or
                    set(entry) != {'path', 'text'} or not isinstance(entry['path'], str) or
                    not isinstance(entry['text'], str) for entry in entries)):
                counts['malformed_instruction_context_returns'] += 1
                continue
            counts['explicit_empty_instruction_context_returns'] += not entries
            for entry in entries:
                counts['instruction_bodies_delivered'] += 1
                counts['domain_instruction_bodies_delivered'] += entry['path'] != 'AGENTS.md'
                matched = instruction_texts.get(entry['path']) == entry['text']
                counts['instruction_bodies_matching_snapshot'] += matched
                counts['instruction_bodies_not_matching_snapshot'] += not matched
    # The inherited descriptive counter predates focus_select. Correct its
    # interpretation here, without changing the historical analyzer/results.
    counts['focused_edit_calls'] = counts['focused_mutation_attempts']
    return counts
