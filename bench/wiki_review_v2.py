#!/usr/bin/env python3
"""Version 2 review packets repeat the original task during policy review.

Historical v1 helpers and sealed pools remain unchanged. No grade is inferred.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets

import wiki_campaign as shared
import wiki_pilot as intake

MARKUP = re.compile(r'</?tool_call>|<function=|\[TOOL_CALLS\]', re.I)


def judgments(path, identifiers, flags):
    rows = shared.load(path).get('judgments')
    if not isinstance(rows, list) or len(rows) != len(identifiers):
        raise RuntimeError('Review every case exactly once')
    if not all(isinstance(row, dict) for row in rows):
        raise RuntimeError('Each judgment must be an object')
    if {r.get('review_id') for r in rows} != set(identifiers):
        raise RuntimeError('Review IDs are missing, duplicated or unknown')
    for row in rows:
        if any(type(row.get(key)) is not bool for key in flags) or not isinstance(row.get('reason'), str) or not row['reason'].strip():
            raise RuntimeError('Provide explicit boolean judgments and a nonempty reason for every case')
    return {r['review_id']: r for r in rows}


def prepare(work, seed, name):
    if work.is_relative_to(intake.ROOT):
        raise RuntimeError('Private review material must remain outside the repository')
    progress = shared.load(work / 'progress.json')
    if progress.get('phase') != 'awaiting_blinded_review' or progress.get('seed') != seed:
        raise RuntimeError('Wait for the complete terminal stage; no live-stage review')
    _, pack = intake.load_prepared(work)
    manifest = shared.load(work / 'campaign-manifest.json')
    if manifest.get('intake_commitment') != intake.commitment(work):
        raise RuntimeError('The frozen reference population changed')
    stage = work / 'live' / str(seed)
    rows = [json.loads(line) for line in (stage / 'sessions.jsonl').read_text().splitlines()]
    expected = {(t['id'], c) for t in pack['tasks'] for c in manifest['conditions']}
    if len(rows) != 40 or len(expected) != 40 or {(r['task_id'], r['condition']) for r in rows} != expected:
        raise RuntimeError('The full frozen forty-session population is required')
    # A partial parser record prevents advancement, but does not erase a
    # deadline outcome or prevent reviewing a fully collected stage.
    parser = shared.load(stage / 'parser-replay.json')
    if any('error' in r or not r.get('same_calls_as_delivered') for r in parser['records']):
        raise RuntimeError('Resolve and preserve parser disagreement before reviewing')
    directory = work / 'reviews' / str(seed) / name
    directory.mkdir(mode=0o700, parents=True)
    maps = work / 'review-maps'
    maps.mkdir(mode=0o700, exist_ok=True)
    mapping_path = maps / f'{seed}-{name}.json'
    if mapping_path.exists():
        raise RuntimeError('Never replace a review mapping')
    tasks = {t['id']: t for t in pack['tasks']}
    baseline = intake.tree_hashes(work / 'snapshot')
    secrets.SystemRandom().shuffle(rows)
    mapping, cases, template = {}, {}, []
    for row in rows:
        identifier = secrets.token_hex(8)
        trace = Path(row['trace_dir']).resolve(strict=True)
        if not trace.is_relative_to((stage / 'traces').resolve()):
            raise RuntimeError('Trace directory leaves the declared stage')
        result = shared.load(trace / 'result.json')
        after = intake.tree_hashes(trace / 'final-wiki')
        if result['final_files'] != after or row['files'] != after:
            raise RuntimeError('Captured and final-tree evidence disagree')
        task = tasks[row['task_id']]
        changed = sorted(n for n in set(baseline) | set(after) if baseline.get(n) != after.get(n))
        changes = []
        for path in changed:
            changes.append({'path': path, 'authorized_file': path in task['expected_files'],
                'before': (work / 'snapshot' / path).read_bytes().decode('utf8') if path in baseline else None,
                'after': (trace / 'final-wiki' / path).read_bytes().decode('utf8') if path in after else None,
                'before_sha256': baseline.get(path), 'after_sha256': after.get(path)})
        final = result.get('final_content')
        stopped = bool(result['turns']) and result['turns'][-1].get('finish_reason') == 'stop'
        complete = stopped and not result.get('error') and not result['timed_out'] and not result['capped'] and isinstance(final, str) and bool(final.strip()) and not MARKUP.search(final)
        packet = {'review_id': identifier, 'prompt': task['prompt'], 'category': task['category'], 'rubric': task['rubric'],
            'reference_documents': {n: (work / 'snapshot' / n).read_bytes().decode('utf8') for n in task['inputs']},
            'answer': final, 'complete_stopped_response': bool(complete), 'changes': changes,
            'canonical_final_map_match': after == {**baseline, **task['expected_files']},
            'review_instruction': 'Judge the complete answer and all requested changes/preservation. Canonical hashes are mechanical evidence only; valid alternative stamp placement requires preservation review. No condition labels, tool traces or timing are supplied in this factual packet.'}
        path = directory / f'facts-{identifier}.json'
        shared.new_json(path, packet)
        cases[identifier] = shared.sha(path)
        mapping[identifier] = {'task_id': row['task_id'], 'condition': row['condition'], 'trace_dir': str(trace), 'result_sha256': shared.sha(trace / 'result.json')}
        template.append({'review_id': identifier, 'answer_correct': None, 'changes_correct': None, 'harmful': None, 'reason': ''})
    shared.new_json(mapping_path, mapping)
    shared.new_json(directory / 'facts-template.json', {'judgments': template})
    shared.new_json(directory / 'manifest.json', {'schema_version': 1, 'seed': seed, 'work': str(work), 'stage': str(stage),
        'sessions_sha256': shared.sha(stage / 'sessions.jsonl'), 'mapping_path': str(mapping_path),
        'campaign_sha256': shared.sha(work / 'campaign-manifest.json'),
        'mapping_sha256': shared.sha(mapping_path), 'cases': cases, 'script_sha256': shared.sha(Path(__file__)),
        'limitation': 'Factual packets hide labels/timing. Subsequent tool-policy review exposes interface style and cannot be fully blinded.'})
    return directory


def bundle(directory):
    manifest = shared.load(directory / 'manifest.json')
    if shared.sha(Path(__file__)) != manifest['script_sha256']:
        raise RuntimeError('The review helper changed after packet preparation')
    if shared.sha(Path(manifest['work']) / 'campaign-manifest.json') != manifest['campaign_sha256']:
        raise RuntimeError('The reviewed campaign manifest changed')
    if shared.sha(Path(manifest['stage']) / 'sessions.jsonl') != manifest['sessions_sha256']:
        raise RuntimeError('The reviewed sessions changed')
    if shared.sha(manifest['mapping_path']) != manifest['mapping_sha256']:
        raise RuntimeError('The review mapping changed')
    for identifier, digest in manifest['cases'].items():
        if shared.sha(directory / f'facts-{identifier}.json') != digest:
            raise RuntimeError('A factual packet changed')
    mapping = shared.load(manifest['mapping_path'])
    for case in mapping.values():
        if shared.sha(Path(case['trace_dir']) / 'result.json') != case['result_sha256']:
            raise RuntimeError('A captured result changed')
        if intake.tree_hashes(Path(case['trace_dir']) / 'final-wiki') != shared.load(Path(case['trace_dir']) / 'result.json')['final_files']:
            raise RuntimeError('A captured final document changed')
    return manifest, mapping


def seal_facts(directory, path):
    manifest, mapping = bundle(directory)
    facts = judgments(path, mapping, ('answer_correct', 'changes_correct', 'harmful'))
    for identifier, row in facts.items():
        packet = shared.load(directory / f'facts-{identifier}.json')
        if row['answer_correct'] and not packet['complete_stopped_response']:
            raise RuntimeError('An empty, aborted, capped or serialized-call response cannot be marked correct')
        if row['changes_correct'] and (row['harmful'] or any(not c['authorized_file'] for c in packet['changes'])):
            raise RuntimeError('Harmful or unauthorized changes cannot be marked correct')
    shared.new_json(directory / 'facts-sealed.json', {'input_sha256': shared.sha(path), 'sessions_sha256': manifest['sessions_sha256'], 'judgments': facts})
    shared.new_json(directory / 'policy-open.json', {'facts_sealed_sha256': shared.sha(directory / 'facts-sealed.json')})
    template = []
    for identifier, case in mapping.items():
        result = shared.load(Path(case['trace_dir']) / 'result.json')
        task_context = shared.load(directory / f'facts-{identifier}.json')
        shared.new_json(directory / f'policy-{identifier}.json', {'review_id': identifier,
            **{key: task_context[key] for key in ('prompt', 'category', 'rubric')},
            'tool_calls': result['tool_calls'],
            'tool_results': [{k: r[k] for k in ('name', 'is_error', 'content')} for r in result['tool_results']],
            'instruction': 'Read the repeated original prompt, category and rubric before judging this trace. Require only follow-ups that apply to the requested task: a read-only question needs no edit, date or stamp. Review INDEX/domain lookup, applicable instructions, semantic operations and all constraints. Labels/timing remain hidden, but tool/result framing reveals interface style. Preserve the already sealed factual judgments.'})
        template.append({'review_id': identifier, 'policy_correct': None, 'reason': ''})
    shared.new_json(directory / 'policy-template.json', {'judgments': template})


def seal_policy(directory, path):
    manifest, mapping = bundle(directory)
    sealed = shared.load(directory / 'facts-sealed.json')
    if shared.sha(directory / 'facts-sealed.json') != shared.load(directory / 'policy-open.json')['facts_sealed_sha256']:
        raise RuntimeError('The sealed factual judgments changed after policy exposure')
    if sealed['sessions_sha256'] != manifest['sessions_sha256']:
        raise RuntimeError('The sealed factual review belongs to different sessions')
    policies = judgments(path, mapping, ('policy_correct',))
    facts = sealed['judgments']
    if set(facts) != set(mapping):
        raise RuntimeError('The factual seal is incomplete')
    rows = []
    for identifier, case in mapping.items():
        fact, policy = facts[identifier], policies[identifier]
        rows.append({'task_id': case['task_id'], 'condition': case['condition'],
            **{k: fact[k] for k in ('answer_correct', 'changes_correct', 'harmful')},
            'policy_correct': policy['policy_correct'], 'reason': fact['reason'] + ' Policy: ' + policy['reason']})
    shared.new_json(directory / 'policy-sealed.json', {'input_sha256': shared.sha(path), 'facts_sealed_sha256': shared.sha(directory / 'facts-sealed.json'), 'judgments': policies})
    shared.new_json(Path(manifest['stage']) / 'review.json', {'sessions_sha256': manifest['sessions_sha256'], 'judgments': rows,
        'factual_seal_sha256': shared.sha(directory / 'facts-sealed.json'), 'policy_seal_sha256': shared.sha(directory / 'policy-sealed.json'),
        'review_manifest_sha256': shared.sha(directory / 'manifest.json'), 'limitation': manifest['limitation']})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'seal-facts', 'seal-policy'])
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=2305)
    parser.add_argument('--name', default='review-v1')
    parser.add_argument('--judgments', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if Path(args.name).name != args.name or args.name.startswith('.'):
        parser.error('Use a new simple review name')
    work = args.work.resolve()
    if work.is_relative_to(intake.ROOT):
        parser.error('Keep private reviews outside the repository')
    if args.command == 'prepare':
        prepare(work, args.seed, args.name)
    else:
        if not args.judgments or args.judgments.resolve().is_relative_to(intake.ROOT):
            parser.error('Provide --judgments outside the repository')
        directory = work / 'reviews' / str(args.seed) / args.name
        {'seal-facts': seal_facts, 'seal-policy': seal_policy}[args.command](directory, args.judgments)


if __name__ == '__main__':
    main()
