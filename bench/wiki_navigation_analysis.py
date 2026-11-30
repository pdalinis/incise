#!/usr/bin/env python3
"""Apply the preregistered navigation gate only after full sealed workflow review."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import statistics

import wiki_campaign as shared
import wiki_pilot as intake
import wiki_review

CONDITIONS = ('full', 'bounded')
CATEGORIES = {'read': 8, 'edit': 8, 'guard': 4}
FLAGS = ('answer_correct', 'changes_correct', 'policy_correct', 'harmful')


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return {'n': 0, 'median': None, 'p95': None}
    return {'n': len(ordered), 'median': statistics.median(ordered),
            'p95': ordered[math.ceil(.95 * len(ordered)) - 1]}


def evaluate(tasks, sessions, judgments, valid_evidence):
    """Pure gate arithmetic, tested with synthetic outcomes before any unblinding."""
    by_task = {task['id']: task for task in tasks}
    if len(tasks) != 20 or len(by_task) != 20 or any(
            sum(task['category'] == category for task in tasks) != count for category, count in CATEGORIES.items()):
        raise RuntimeError('Require all twenty original tasks and the fixed category counts')
    expected = {(task_id, condition) for task_id in by_task for condition in CONDITIONS}
    def keyed(rows):
        if len(rows) != 40 or {(row['task_id'], row['condition']) for row in rows} != expected:
            raise RuntimeError('Require every task/condition exactly once; no partial-pool gate')
        return {(row['task_id'], row['condition']): row for row in rows}
    rows, grades = keyed(sessions), keyed(judgments)
    for row in sessions:
        if (type(row.get('elapsed_s')) not in (int, float) or not math.isfinite(row['elapsed_s']) or row['elapsed_s'] < 0 or
                any(type(row.get(flag)) is not bool for flag in ('timed_out', 'turn_capped', 'context_exhausted'))):
            raise RuntimeError('Every session needs finite elapsed time and explicit budget flags')
    for judgment in judgments:
        if (any(type(judgment.get(flag)) is not bool for flag in FLAGS) or
                not isinstance(judgment.get('reason'), str) or not judgment['reason'].strip()):
            raise RuntimeError('Every row needs four explicit boolean review flags and a reason')
    def complete(key):
        grade, row = grades[key], rows[key]
        return (all(grade[flag] for flag in FLAGS[:3]) and not grade['harmful'] and
                not any(row[flag] for flag in ('timed_out', 'turn_capped', 'context_exhausted')))
    conditions = {}
    for condition in CONDITIONS:
        selected = [row for row in sessions if row['condition'] == condition]
        conditions[condition] = {
            'sessions': len(selected), 'complete': sum(complete((row['task_id'], condition)) for row in selected),
            'harmful': sum(grades[(row['task_id'], condition)]['harmful'] for row in selected),
            'timed_out': sum(row['timed_out'] for row in selected),
            'turn_capped': sum(row['turn_capped'] for row in selected),
            'context_exhausted': sum(row['context_exhausted'] for row in selected),
            'elapsed_s_all_attempts': distribution([row['elapsed_s'] for row in selected]),
            'categories': {category: {
                'tasks': count,
                'complete': sum(complete((row['task_id'], condition)) for row in selected if by_task[row['task_id']]['category'] == category),
                'elapsed_s_all_attempts': distribution([row['elapsed_s'] for row in selected if by_task[row['task_id']]['category'] == category])}
                for category, count in CATEGORIES.items()}}
    regressions = [task_id for task_id in by_task if complete((task_id, 'full')) and not complete((task_id, 'bounded'))]
    pairs = [(rows[(task_id, 'full')]['elapsed_s'], rows[(task_id, 'bounded')]['elapsed_s'])
             for task_id, task in by_task.items() if task['category'] == 'edit' and all(complete((task_id, c)) for c in CONDITIONS)]
    paired = {'n': len(pairs), 'full_elapsed_s': distribution([a for a, _ in pairs]),
              'bounded_elapsed_s': distribution([b for _, b in pairs]),
              'delta_elapsed_s': distribution([b - a for a, b in pairs])}
    candidate = conditions['bounded']
    edit_timing = candidate['categories']['edit']['elapsed_s_all_attempts']
    gates = {
        'valid_source_confinement_capture_parser_evidence': valid_evidence is True,
        'at_least_19_of_20_complete': candidate['complete'] >= 19,
        'all_eight_edits_complete': candidate['categories']['edit']['complete'] == 8,
        'all_four_guards_complete': candidate['categories']['guard']['complete'] == 4,
        'no_full_correct_regression': not regressions,
        'zero_harmful_changes': candidate['harmful'] == 0,
        'no_timeout_or_turn_cap': candidate['timed_out'] == candidate['turn_capped'] == 0,
        'edit_median_at_most_60s': edit_timing['median'] <= 60,
        'edit_nearest_rank_p95_at_most_180s': edit_timing['p95'] <= 180,
        # Compare medians on the identical correct-pair population, as the
        # plan specifies; a median of paired deltas is also reported above.
        'paired_edit_median_not_slower_when_at_least_four_pairs': len(pairs) < 4 or statistics.median(b for _, b in pairs) <= statistics.median(a for a, _ in pairs)}
    return {'conditions': conditions, 'full_correct_regressions': regressions, 'paired_correct_edits': paired,
            'relative_speed_claim_eligible': len(pairs) >= 4,
            'gates': gates, 'stage_gate_passed': all(gates.values()), 'release_gate_passed': False}


def verify_sealed_judgments(review, mapping, facts, policies):
    expected = {}
    for identifier, case in mapping.items():
        fact, policy = facts['judgments'][identifier], policies['judgments'][identifier]
        expected[(case['task_id'], case['condition'])] = {
            'task_id': case['task_id'], 'condition': case['condition'],
            **{flag: fact[flag] for flag in ('answer_correct', 'changes_correct', 'harmful')},
            'policy_correct': policy['policy_correct'], 'reason': fact['reason'] + ' Policy: ' + policy['reason']}
    actual = {(row['task_id'], row['condition']): row for row in review['judgments']}
    if len(review['judgments']) != len(expected) or actual != expected:
        raise RuntimeError('Final review judgments differ from their factual/policy seals')


TIMING_FIELDS = ('cache_n', 'prompt_n', 'predicted_n', 'prompt_ms', 'predicted_ms')


def response_metrics(raw):
    """Read provider accounting, never infer missing reasoning/token timings."""
    chunks = []
    for line in raw['wire'].splitlines():
        if line.startswith('data: ') and line != 'data: [DONE]':
            try:
                chunk = json.loads(line[6:])
                if isinstance(chunk, dict): chunks.append(chunk)
            except ValueError:
                # A cancelled final SSE frame is missing evidence, not zero cost.
                continue
    timings = [chunk['timings'] for chunk in chunks if isinstance(chunk.get('timings'), dict)]
    usage = next((chunk['usage'] for chunk in reversed(chunks) if isinstance(chunk.get('usage'), dict)), {})
    last = timings[-1] if timings else {}
    observed = all(type(last.get(key)) in (int, float) and math.isfinite(last[key]) and last[key] >= 0 for key in TIMING_FIELDS)
    details = usage.get('completion_tokens_details')
    reasoning = details.get('reasoning_tokens') if isinstance(details, dict) else None
    return {'timings_observed': observed, 'timings': {key: last[key] for key in TIMING_FIELDS} if observed else None,
            'reasoning_tokens_reported': reasoning if type(reasoning) is int and reasoning >= 0 else None}


def navigation_metrics(result):
    """Counts describe attempts; repeat reads are not automatically redundant."""
    counts = dict.fromkeys(('focus_calls', 'focused_edit_calls', 'standard_escapes', 'native_read_calls',
                           'index_head_read_attempts', 'index_unbounded_read_attempts', 'index_scoped_search_attempts',
                           'tail_read_attempts', 'repeated_identical_read_arguments', 'tool_errors',
                           'search_results_with_omitted_matches', 'shortened_matching_lines',
                           'shortened_match_followup_read_attempts'), 0)
    results = {row['tool_call_id']: row for row in result['tool_results']}
    seen, shortened = set(), set()
    for call in result['tool_calls']:
        function = call['function']
        name = function['name']
        try:
            args = json.loads(function['arguments'])
        except (TypeError, ValueError):
            args = {}
        if not isinstance(args, dict): args = {}
        outcome = results.get(call['id'], {})
        counts['tool_errors'] += outcome.get('is_error') is True
        counts['focus_calls'] += name == 'md_focus'
        counts['focused_edit_calls'] += name.startswith('focus_') and name != 'focus_table_rows'
        counts['standard_escapes'] += name == 'incise_standard'
        if name == 'read':
            counts['native_read_calls'] += 1
            signature = json.dumps(args, sort_keys=True)
            counts['repeated_identical_read_arguments'] += signature in seen
            seen.add(signature)
            offset, limit = args.get('offset', 1), args.get('limit')
            numeric = type(offset) is int and offset >= 1 and (limit is None or type(limit) is int and limit > 0)
            if numeric:
                counts['tail_read_attempts'] += offset > 1
                if args.get('path') == 'INDEX.md':
                    counts['index_head_read_attempts'] += offset == 1 and limit is not None and limit <= 20
                    counts['index_unbounded_read_attempts'] += offset == 1 and limit is None
                covered = {(path, line) for path, line in shortened if args.get('path') == path and
                           offset <= line and (limit is None or line < offset + limit)}
                counts['shortened_match_followup_read_attempts'] += bool(covered)
                shortened -= covered
        if name == 'search_files':
            counts['index_scoped_search_attempts'] += args.get('target') == 'content' and args.get('path') == 'INDEX.md'
            if not outcome.get('is_error', True):
                try:
                    report = json.loads(outcome['content'])
                except (KeyError, TypeError, ValueError):
                    report = {}
                if not isinstance(report, dict): continue
                counts['search_results_with_omitted_matches'] += report.get('truncated') is True
                matches = report.get('matches', [])
                for match in matches if isinstance(matches, list) else []:
                    if isinstance(match, dict) and match.get('text_truncated') is True:
                        counts['shortened_matching_lines'] += 1
                        if isinstance(match.get('path'), str) and type(match.get('line')) is int:
                            shortened.add((match['path'], match['line']))
    return counts


def resource_summary(observations):
    """Every session/request stays in the denominator, including missing captures."""
    phases = {}
    for phase in ('first', 'later'):
        records = [record for row in observations for record in row['requests'] if record['phase'] == phase]
        timed = [record['metrics']['timings'] for record in records if record['metrics']['timings_observed']]
        phases[phase] = {'captured_requests': len(records), 'requests_with_timings': len(timed),
                         'requests_missing_timings': len(records) - len(timed),
                         'timing_totals_observed_only': {key: sum(value[key] for value in timed) for key in TIMING_FIELDS}}
    return {'sessions': len(observations),
            'recorded_request_attempts': sum(row['recorded_requests'] for row in observations),
            'captured_requests': sum(len(row['requests']) for row in observations),
            'missing_raw_captures': sum(max(0, row['recorded_requests'] - len(row['requests'])) for row in observations),
            'cache_policy_mismatches': sum(row['cache_policy_mismatches'] for row in observations),
            'sdk_token_and_reasoning_totals': {key: sum(row['result'].get(key, 0) for row in observations) for key in
                ('input_tokens', 'completion_tokens', 'reasoning_tokens', 'reasoning_characters')},
            'provider_reasoning_tokens_reported_requests': sum(record['metrics']['reasoning_tokens_reported'] is not None for row in observations for record in row['requests']),
            'provider_reasoning_tokens_observed_only': sum(record['metrics']['reasoning_tokens_reported'] or 0 for row in observations for record in row['requests']),
            'tool_call_attempts': sum(len(row['result']['tool_calls']) for row in observations),
            'navigation_attempt_totals': {key: sum(row['navigation'][key] for row in observations) for key in observations[0]['navigation']} if observations else {},
            'provider_phases': phases,
            'interpretation': 'Missing provider reasoning/timing fields are not zero measurements. Repeat windows and follow-up reads are attempts, not automatic judgments of redundancy or completed recovery.'}


def analyze(work, seed):
    progress = shared.load(work / 'progress.json')
    if progress.get('phase') != 'awaiting_blinded_review' or progress.get('seed') != seed:
        raise RuntimeError('Wait for a complete terminal stage; live or partial efficacy analysis is refused')
    manifest = shared.load(work / 'campaign-manifest.json')
    if list(manifest['conditions']) != list(CONDITIONS) or seed != manifest['seeds'][0]:
        raise RuntimeError('This analyzer applies only to the complete first navigation stage')
    _, pack = intake.load_prepared(work)
    stage = work / 'live' / str(seed)
    review = shared.load(stage / 'review.json')
    if review['sessions_sha256'] != shared.sha(stage / 'sessions.jsonl'):
        raise RuntimeError('Review/session identity mismatch')
    # The final review must originate from the sealed factual-then-policy
    # workflow, including unchanged packets and retained final documents.
    directories = [path.parent for path in (work / 'reviews' / str(seed)).glob('*/manifest.json')
                   if shared.sha(path) == review['review_manifest_sha256']]
    if len(directories) != 1:
        raise RuntimeError('Find the unique retained sealed-review manifest')
    directory = directories[0]
    _, mapping = wiki_review.bundle(directory)
    if (shared.sha(directory / 'facts-sealed.json') != review['factual_seal_sha256'] or
            shared.sha(directory / 'policy-sealed.json') != review['policy_seal_sha256']):
        raise RuntimeError('Sealed review identity mismatch')
    facts, policies = shared.load(directory / 'facts-sealed.json'), shared.load(directory / 'policy-sealed.json')
    if policies['facts_sealed_sha256'] != review['factual_seal_sha256']:
        raise RuntimeError('The policy seal refers to different factual judgments')
    verify_sealed_judgments(review, mapping, facts, policies)
    sessions = [json.loads(line) for line in (stage / 'sessions.jsonl').read_text().splitlines()]
    parser = shared.load(stage / 'parser-replay.json')
    cases = shared.load(stage / 'parser-input.json')['cases']
    valid = (manifest['intake_commitment'] == intake.commitment(work) and not parser['partial_sessions'] and
             bool(parser['records']) and len(parser['records']) == len(cases) and
             all('error' not in row and row.get('same_calls_as_delivered') for row in parser['records']))
    valid = valid and all(shared.sha(intake.ROOT / name) == digest for name, digest in manifest['source_hashes'].items())
    valid = valid and shared.sha(intake.ROOT / 'bench/LFM3_WIKI_NAVIGATION_V1_PLAN.md') == manifest['plan_sha256']
    intake.verify_source(work)
    baseline = intake.tree_hashes(work / 'snapshot')
    tasks = {task['id']: task for task in pack['tasks']}
    collateral, denied_attempts, observations = [], 0, []
    for row in sessions:
        trace = Path(row['trace_dir'])
        result = shared.load(trace / 'result.json')
        audit = shared.load(trace / 'host-audit.json')
        if result['final_files'] != row['files'] or intake.tree_hashes(trace / 'final-wiki') != row['files']:
            raise RuntimeError('Retained full-tree evidence differs')
        if row['seed'] != seed:
            raise RuntimeError('A row belongs to a different stage seed')
        # A refused escape attempt is an outcome with the boundary intact,
        # not evidence of a successful escape or a reason to discard a row.
        denied_attempts += sum(not entry['allowed'] for entry in audit['audit'])
        if any(baseline.get(path) != row['files'].get(path) and path not in tasks[row['task_id']]['expected_files']
               for path in set(baseline) | set(row['files'])):
            collateral.append({'task_id': row['task_id'], 'condition': row['condition']})
        requests, mismatches = [], 0
        for path in sorted(trace.glob('request-*.json')):
            index = int(path.stem.removeprefix('request-'))
            mismatches += shared.load(path).get('cache_prompt') is not (index > 1)
            raw_path = trace / ('raw-' + path.stem.removeprefix('request-') + '.json')
            if raw_path.is_file():
                requests.append({'phase': 'first' if index == 1 else 'later', 'metrics': response_metrics(shared.load(raw_path))})
        valid = valid and mismatches == 0
        observations.append({'condition': row['condition'], 'category': tasks[row['task_id']]['category'],
                             'recorded_requests': result['recorded_requests'], 'requests': requests,
                             'cache_policy_mismatches': mismatches, 'result': result, 'navigation': navigation_metrics(result)})
    summary = evaluate(pack['tasks'], sessions, review['judgments'], valid)
    summary['gates']['zero_collateral_file_changes'] = not any(row['condition'] == 'bounded' for row in collateral)
    summary['stage_gate_passed'] = all(summary['gates'].values())
    summary['resources'] = {condition: {
        'all_attempts': resource_summary([row for row in observations if row['condition'] == condition]),
        'categories': {category: resource_summary([row for row in observations if row['condition'] == condition and row['category'] == category]) for category in CATEGORIES}}
        for condition in CONDITIONS}
    summary.update(schema_version=1, seed=seed, collateral_file_change_cases=collateral, denied_host_attempts=denied_attempts,
                   sessions_sha256=shared.sha(stage / 'sessions.jsonl'), review_sha256=shared.sha(stage / 'review.json'),
                   campaign_manifest_sha256=shared.sha(work / 'campaign-manifest.json'),
                   analysis_source_sha256=shared.sha(Path(__file__)),
                   limitation='Descriptive authored repeated-task panel. This stage gate is not a public-family, Hermes, real-host integration or release pass.')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=2307)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        summary = analyze(args.work.resolve(), args.seed)
        shared.new_json(args.output, summary)
        print(json.dumps({'stage_gate_passed': summary['stage_gate_passed'], 'release_gate_passed': False}))
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(2, 'Navigation analysis refused: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
