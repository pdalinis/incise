"""Post-hoc context-v3 cache associations; no inference or workflow regrading."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from statistics import median

import wiki_campaign as shared
import wiki_context_analysis as evidence
import wiki_navigation_analysis as navigation


GROUPS = ('first', 'unchanged', 'tools_only', 'system_only', 'tools_and_system')


def surfaces(request):
    """Compare decoded values: array order matters, object key order does not."""
    if not isinstance(request.get('tools'), list) or not isinstance(request.get('messages'), list):
        raise ValueError('Require complete retained request tools and messages')
    messages = request['messages']
    if any(not isinstance(message, dict) for message in messages):
        raise ValueError('Malformed retained message')
    return request['tools'], [message for message in messages if message.get('role') in ('system', 'developer')]


def transition(previous, current):
    tools, system = surfaces(current)
    if previous is None:
        return 'first'
    old_tools, old_system = surfaces(previous)
    changed_tools, changed_system = tools != old_tools, system != old_system
    if changed_tools and changed_system:
        return 'tools_and_system'
    if changed_tools:
        return 'tools_only'
    return 'system_only' if changed_system else 'unchanged'


def summarize(records):
    timed = [row['timings'] for row in records if row['timings'] is not None]
    totals = {key: sum(row[key] for row in timed) for key in navigation.TIMING_FIELDS}
    denominator = totals['cache_n'] + totals['prompt_n']
    return {
        'attempts': len(records), 'requests_with_timings': len(timed),
        'requests_missing_timings': len(records) - len(timed),
        'zero_cache_requests_with_timings': sum(row['cache_n'] == 0 for row in timed),
        'timing_totals_observed_only': totals,
        'timing_medians_observed_only': {
            key: median(row[key] for row in timed) if timed else None for key in navigation.TIMING_FIELDS},
        'aggregate_cached_fraction_observed_only': totals['cache_n'] / denominator if denominator else None,
        'median_serialized_tool_characters': median(row['tool_chars'] for row in records) if records else None,
        'median_serialized_system_characters': median(row['system_chars'] for row in records) if records else None,
    }


def collect(trace):
    paths = sorted(trace.glob('request-*.json'))
    if [path.name for path in paths] != [f'request-{i:04d}.json' for i in range(1, len(paths) + 1)]:
        raise ValueError('Require contiguous retained request numbering')
    previous, records = None, []
    for index, path in enumerate(paths, 1):
        request = shared.load(path)
        if request.get('cache_prompt') is not (index > 1):
            raise ValueError('Frozen within-session cache policy differs')
        tools, system = surfaces(request)
        raw = trace / f'raw-{index:04d}.json'
        metrics = navigation.response_metrics(shared.load(raw)) if raw.is_file() else None
        records.append({
            'transition': transition(previous, request),
            'tool_chars': len(json.dumps(tools, ensure_ascii=False)),
            'system_chars': len(json.dumps(system, ensure_ascii=False)),
            'timings': metrics['timings'] if metrics and metrics['timings_observed'] else None,
        })
        previous = request
    return records


def analyze(args):
    # Verify terminality, every retained byte, source identity and both review
    # seals before loading request histories. No new outputs go into the stage.
    proof = evidence.check_proof(args, args.proof)
    review = evidence.sealed_review(args.work, args.seed)
    stage = args.work / 'live' / str(args.seed)
    sessions = evidence.rows(stage / 'sessions.jsonl')
    arms = {}
    for arm in ('baseline', 'candidate'):
        records = []
        for row in sessions:
            if row['condition'] != arm:
                continue
            trace = stage / 'traces' / row['task_id'] / arm
            if Path(row['trace_dir']) != trace:
                raise ValueError('Unexpected retained trace directory')
            session_records = collect(trace)
            if len(session_records) != shared.load(trace / 'result.json')['recorded_requests']:
                raise ValueError('A request attempt is missing from the retained history')
            records.extend(session_records)
        arms[arm] = {'all': summarize(records), 'groups': {
            group: summarize([row for row in records if row['transition'] == group]) for group in GROUPS}}
    if sum(arm['all']['attempts'] for arm in arms.values()) != proof['byte_audited_requests']:
        raise ValueError('Cache audit does not account for every byte-audited request')
    return {
        'schema_version': 1, 'study': 'lfm3-wiki-context-v3-cache-posthoc-v1',
        'post_hoc': True, 'does_not_change_preregistered_gates': True,
        'campaign_sha256': shared.sha(args.work / 'campaign-manifest.json'),
        'evidence_proof_sha256': shared.sha(args.proof),
        'factual_seal_sha256': review['factual_seal_sha256'],
        'policy_seal_sha256': review['policy_seal_sha256'],
        'analyzer_sha256': shared.sha(Path(__file__)),
        'conditions': arms,
        'limitations': [
            'Observational associations in completed traces; no causal effect or new model qualification.',
            'Transitions compare decoded tool arrays and system/developer messages; object key order is ignored.',
            'Unchanged excludes tool/system transitions only; growing conversation history can still change the rendered prefix.',
            'Provider cache_n and prompt_n are retained as reported; cached fraction uses cache_n/(cache_n+prompt_n).',
            'Timing totals and medians exclude unknown timings; all attempts remain in counts, including deadline partials.',
            'Character counts describe serialized decoded values, not model tokens or exact rendered prompts.',
            'Transition groups mix task types and positions and are not randomized controls.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=2315)
    for name in ('binary', 'sdk', 'probe', 'model', 'proof', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.work = args.work.resolve(strict=True)
    args.output = args.output.resolve()
    if (args.work.is_relative_to(evidence.intake.ROOT) or
            args.output.is_relative_to(evidence.intake.ROOT) or
            args.output.is_relative_to(args.work / 'live')):
        parser.error('Keep private input/output outside Git and output outside retained live evidence')
    shared.new_json(args.output, analyze(args))
    print(json.dumps({'post_hoc_cache_audit_complete': True, 'does_not_change_preregistered_gates': True}))


if __name__ == '__main__':
    main()
