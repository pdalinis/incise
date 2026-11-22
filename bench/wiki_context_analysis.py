"""Terminal-only evidence verification and sealed context-v3 workflow analysis.

Keep verification artifacts private; export only reviewed aggregate analysis.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat

import wiki_campaign as shared
import wiki_capture_audit
import wiki_context_cleanup_campaign as campaign
import wiki_context_gate as gate
import wiki_context_metrics as metrics
import wiki_navigation_analysis as navigation
import wiki_pilot as intake
import wiki_review


def require_terminal(work, seed):
    """This must run before loading sessions, results or any review artifact."""
    progress = shared.load(work / 'progress.json')
    if (seed != 2315 or progress.get('phase') != 'awaiting_blinded_review' or
            progress.get('seed') != seed or progress.get('completed') != 40 or
            progress.get('total') != 40):
        raise RuntimeError('Require the complete terminal first context-v3 stage; no live or partial analysis')


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def analysis_sources():
    return {str(path.resolve()): shared.sha(path) for path in (
        Path(__file__), Path(gate.__file__), Path(metrics.__file__),
        Path(navigation.__file__), Path(wiki_review.__file__), Path(wiki_capture_audit.__file__))}


def stage_files(stage):
    if stage.resolve(strict=True) != stage:
        raise RuntimeError('Stage root must be canonical without links')
    result = {}
    for path in stage.rglob('*'):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise RuntimeError('Unexpected link or special file in retained evidence')
        if stat.S_ISREG(mode):
            result[path.relative_to(stage).as_posix()] = shared.sha(path)
    return result


def frozen_identity(args, preflight):
    require_terminal(args.work, args.seed)
    manifest_path = args.work / 'campaign-manifest.json'
    manifest = shared.load(manifest_path)
    if (preflight.get('study') != 'lfm3-wiki-context-v3' or
            preflight.get('campaign_sha256') != shared.sha(manifest_path) or
            manifest.get('seeds') != [2315, 2316] or
            tuple(manifest.get('conditions', {})) != gate.CONDITIONS or
            manifest.get('capture_audit') != 'terminal-v1' or
            manifest.get('cache_policy') != 'within-session' or
            manifest.get('slot_cleanup_seconds') != 60 or
            manifest.get('slot_cleanup_accounting') != 'separate-ledger-v1' or
            manifest.get('max_turns') != 24 or manifest.get('deadline_seconds') != 600 or
            manifest.get('sampling') != shared.SAMPLING):
        raise RuntimeError('The frozen context-v3 identity or protocol differs')
    if (manifest['plan_sha256'] != preflight['plan_sha256'] or
            manifest['plan_sha256'] != shared.sha(campaign.PLAN)):
        raise RuntimeError('The preregistered context-v3 plan changed')
    if any(shared.sha(intake.ROOT / name) != digest for name, digest in manifest['source_hashes'].items()):
        raise RuntimeError('A frozen collector source changed')
    campaign.archive_guard(args.work)
    intake.load_prepared(args.work)
    if manifest['intake_commitment'] != intake.commitment(args.work):
        raise RuntimeError('The frozen intake commitment changed')
    artifacts = {
        'cpu_sha256': Path(manifest['cpu_directory']) / 'manifest.json',
        'parser_input_sha256': args.work / 'parser-preflight-input.json',
        'parser_preflight_sha256': args.work / 'parser-preflight.json',
        'server_props_sha256': args.work / 'server-props.json',
        'ideal_calls_sha256': args.work / 'ideal-calls.json',
        'predecessor_sha256': args.work / 'predecessor.json',
        'binary_sha256': args.binary, 'sdk_sha256': args.sdk,
        'parser_sha256': args.probe, 'model_sha256': args.model,
    }
    if any(shared.sha(path) != manifest[key] for key, path in artifacts.items()):
        raise RuntimeError('A frozen executable or preflight artifact changed')
    for arm in gate.CONDITIONS:
        config = manifest['conditions'][arm]
        if (config.get('focus') is not True or config.get('read_status') != 'plain' or
                config.get('integration') != 'package' or config.get('navigation') != 'default' or
                shared.package_files(Path(config['package'])) != manifest['condition_packages'][arm]):
            raise RuntimeError('A frozen condition package or configuration changed')
    if manifest['package_files'] != manifest['condition_packages']['candidate']:
        raise RuntimeError('The candidate package identity differs')
    cpu = shared.load(artifacts['cpu_sha256'])
    for row in cpu['rows']:
        if shared.sha(Path(row['trace_dir']) / 'request-0001.json') != row['first_request_sha256']:
            raise RuntimeError('A first-request capsule changed')
    stage = args.work / 'live' / str(args.seed)
    if shared.load(stage / 'driver.json')['manifest_sha256'] != shared.sha(manifest_path):
        raise RuntimeError('The collector used a different campaign manifest')
    return manifest


def verify(args, preflight_path, name='analysis-evidence-v1'):
    """Recheck captures without printing answers, condition outcomes or timings."""
    require_terminal(args.work, args.seed)
    if args.work.is_relative_to(intake.ROOT) or Path(name).name != name or name.startswith('.'):
        raise RuntimeError('Use a new simple private verification name outside the repository')
    preflight = shared.load(preflight_path)
    frozen_identity(args, preflight)
    stage = args.work / 'live' / str(args.seed)
    sessions = rows(stage / 'sessions.jsonl')
    gate.inclusive_sessions(sessions, rows(stage / 'slot-cleanup.jsonl'))
    _, pack = intake.load_prepared(args.work)
    if set(gate.session_population(sessions)) != {(task['id'], arm) for task in pack['tasks'] for arm in gate.CONDITIONS}:
        raise RuntimeError('Session population differs from the unchanged task pack')
    baseline = intake.tree_hashes(args.work / 'snapshot')
    for row in sessions:
        expected = stage / 'traces' / row['task_id'] / row['condition']
        trace = Path(row['trace_dir'])
        if row.get('seed') != args.seed or trace != expected or trace.resolve(strict=True) != expected:
            raise RuntimeError('A session leaves its frozen seed or trace directory')
        if shared.load(trace / 'initial-files.json') != baseline:
            raise RuntimeError('A session did not start from the exact sealed source bytes')
    # Preserve failed checks as new named attempts; never replace replay files.
    directory = args.work / name
    directory.mkdir(mode=0o700)
    wiki_capture_audit.replay_stage(args, directory, sessions)
    for file in ('parser-input.json', 'parser-replay.json'):
        if shared.load(directory / file) != shared.load(stage / file):
            raise RuntimeError('Independent retained capture replay differs from the terminal collector replay')
    replay = shared.load(directory / 'parser-replay.json')
    if replay.get('capture_policy') != 'terminal-v1' or replay.get('all_requests_accounted') is not True:
        raise RuntimeError('Complete terminal response-byte accounting is required')
    proof = {'schema_version': 1, 'seed': args.seed, 'work': str(args.work),
             'campaign_sha256': shared.sha(args.work / 'campaign-manifest.json'),
             'preflight_path': str(preflight_path.resolve()), 'preflight_sha256': shared.sha(preflight_path),
             'analysis_sources': analysis_sources(), 'stage_files': stage_files(stage),
             'verified_at': shared.now(), 'sessions': len(sessions),
             'cleanup_records': len(rows(stage / 'slot-cleanup.jsonl')),
             'byte_audited_requests': replay['byte_audited_requests'],
             'complete_parser_cases': len(replay['records']),
             'workflow_judgments_loaded_by_verifier': False,
             'limitation': 'Mechanical evidence only; no model efficacy or release pass.'}
    shared.new_json(directory / 'verification.json', proof)
    return directory / 'verification.json'


def check_proof(args, path):
    require_terminal(args.work, args.seed)
    proof = shared.load(path)
    if (proof.get('schema_version') != 1 or proof.get('seed') != args.seed or
            proof.get('work') != str(args.work) or proof.get('sessions') != 40 or
            proof.get('cleanup_records') != 40 or proof.get('analysis_sources') != analysis_sources() or
            proof.get('campaign_sha256') != shared.sha(args.work / 'campaign-manifest.json') or
            proof.get('preflight_sha256') != shared.sha(Path(proof['preflight_path']))):
        raise RuntimeError('The terminal evidence or analysis source commitment changed')
    current = stage_files(args.work / 'live' / str(args.seed))
    # Review is created after a pre-review verification; all original evidence
    # must remain byte-identical and every other new stage file is refused.
    if 'review.json' not in proof['stage_files']:
        current.pop('review.json', None)
    if current != proof['stage_files']:
        raise RuntimeError('Retained session/capture/checkpoint evidence changed')
    frozen_identity(args, shared.load(Path(proof['preflight_path'])))
    return proof


def sealed_review(work, seed):
    require_terminal(work, seed)
    stage = work / 'live' / str(seed)
    review = shared.load(stage / 'review.json')
    if review['sessions_sha256'] != shared.sha(stage / 'sessions.jsonl'):
        raise RuntimeError('Review/session identity mismatch')
    directories = [path.parent for path in (work / 'reviews' / str(seed)).glob('*/manifest.json')
                   if shared.sha(path) == review['review_manifest_sha256']]
    if len(directories) != 1:
        raise RuntimeError('Find the unique retained factual-then-policy review bundle')
    directory = directories[0]
    _, mapping = wiki_review.bundle(directory)
    if (shared.sha(directory / 'facts-sealed.json') != review['factual_seal_sha256'] or
            shared.sha(directory / 'policy-sealed.json') != review['policy_seal_sha256']):
        raise RuntimeError('Sealed review identity mismatch')
    facts = shared.load(directory / 'facts-sealed.json')
    policies = shared.load(directory / 'policy-sealed.json')
    if policies['facts_sealed_sha256'] != review['factual_seal_sha256']:
        raise RuntimeError('The policy seal belongs to different factual judgments')
    navigation.verify_sealed_judgments(review, mapping, facts, policies)
    return review


def analyze(args, proof_path):
    require_terminal(args.work, args.seed)
    check_proof(args, proof_path)
    review = sealed_review(args.work, args.seed)
    _, pack = intake.load_prepared(args.work)
    tasks = {task['id']: task for task in pack['tasks']}
    stage = args.work / 'live' / str(args.seed)
    sessions = rows(stage / 'sessions.jsonl')
    cleanup = rows(stage / 'slot-cleanup.jsonl')
    baseline = intake.tree_hashes(args.work / 'snapshot')
    instructions = {name: (args.work / 'snapshot' / name).read_bytes().decode('utf8')
                    for name in baseline if name == 'AGENTS.md' or name.endswith('/AGENTS.md')}
    collateral, observations, denied = [], [], 0
    for row in sessions:
        expected_trace = stage / 'traces' / row['task_id'] / row['condition']
        trace = Path(row['trace_dir'])
        if trace != expected_trace or trace.resolve(strict=True) != expected_trace:
            raise RuntimeError('A trace leaves the declared task/condition directory')
        result = shared.load(trace / 'result.json')
        audit = shared.load(trace / 'host-audit.json')
        if (row['seed'] != args.seed or result.get('cpu_scripted') is not False or
                result['final_files'] != row['files'] or intake.tree_hashes(trace / 'final-wiki') != row['files'] or
                result['timed_out'] != row['timed_out'] or result['capped'] != row['turn_capped'] or
                result['elapsed_s'] != row['elapsed_s']):
            raise RuntimeError('Retained outcome/checkpoint evidence differs')
        if (not isinstance(audit.get('audit'), list) or not isinstance(audit.get('checks'), list) or
                any(type(entry.get('allowed')) is not bool for entry in audit['audit']) or
                len(audit['checks']) != result['observer_checks']):
            raise RuntimeError('Missing or malformed host confinement/checker evidence')
        denied += sum(not entry['allowed'] for entry in audit['audit'])
        if any(baseline.get(name) != row['files'].get(name) and name not in tasks[row['task_id']]['expected_files']
               for name in set(baseline) | set(row['files'])):
            collateral.append({'task_id': row['task_id'], 'condition': row['condition']})
        requests, mismatches = [], 0
        for path in sorted(trace.glob('request-*.json')):
            index = int(path.stem.removeprefix('request-'))
            mismatches += shared.load(path).get('cache_prompt') is not (index > 1)
            raw = trace / ('raw-' + path.stem.removeprefix('request-') + '.json')
            if raw.is_file():
                requests.append({'phase': 'first' if index == 1 else 'later',
                                 'metrics': navigation.response_metrics(shared.load(raw))})
        observations.append({'condition': row['condition'], 'category': tasks[row['task_id']]['category'],
                             'recorded_requests': result['recorded_requests'], 'requests': requests,
                             'cache_policy_mismatches': mismatches, 'result': result,
                             'navigation': metrics.workflow_metrics(result, instructions)})
    valid = all(row['cache_policy_mismatches'] == 0 for row in observations)
    summary = gate.evaluate(pack['tasks'], sessions, cleanup, review['judgments'], valid)
    summary['gates']['zero_collateral_file_changes'] = not any(row['condition'] == 'candidate' for row in collateral)
    summary['stage_gate_passed'] = all(summary['gates'].values())
    summary['resources'] = {arm: {
        'all_attempts': navigation.resource_summary([row for row in observations if row['condition'] == arm]),
        'categories': {category: navigation.resource_summary([row for row in observations
                        if row['condition'] == arm and row['category'] == category])
                       for category in navigation.CATEGORIES}}
        for arm in gate.CONDITIONS}
    replay = shared.load(stage / 'parser-replay.json')
    summary['response_accounting'] = {
        'capture_policy': replay['capture_policy'], 'all_requests_accounted': replay['all_requests_accounted'],
        'byte_audited_requests': replay['byte_audited_requests'], 'complete_parser_cases': len(replay['records']),
        'partial_generations_not_parser_passes': {arm: sum(row['condition'] == arm for row in replay['partial_sessions']) for arm in gate.CONDITIONS},
        'non_generation_budget_errors': {arm: sum(row['condition'] == arm for row in replay['non_generation_budget_errors']) for arm in gate.CONDITIONS}}
    summary.update(schema_version=1, study='lfm3-wiki-context-v3', seed=args.seed,
                   collateral_file_change_cases=collateral, denied_host_attempts=denied,
                   sessions_sha256=shared.sha(stage / 'sessions.jsonl'),
                   cleanup_sha256=shared.sha(stage / 'slot-cleanup.jsonl'),
                   review_sha256=shared.sha(stage / 'review.json'),
                   campaign_manifest_sha256=shared.sha(args.work / 'campaign-manifest.json'),
                   verification_sha256=shared.sha(proof_path),
                   analysis_sources_commitment=intake.digest(intake.canonical(analysis_sources())),
                   limitation='Authored twenty-task private panel with one label/timing-hidden factual reviewer, followed by policy review that exposes interface style. This stage is not a second-seed, public-family, Hermes, independent-review, supported-platform CI or release pass.')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('verify', 'analyze'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=2315)
    for name in ('binary', 'sdk', 'probe', 'model'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--preflight', type=Path,
                        default=intake.ROOT / 'bench/results/lfm3_wiki_context_v3_20261121_preflight.json')
    parser.add_argument('--name', default='analysis-evidence-v1')
    parser.add_argument('--proof', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    args.work = args.work.resolve(strict=True)
    if args.work.is_relative_to(intake.ROOT):
        parser.error('Keep private campaign and review evidence outside the repository')
    for name in ('binary', 'sdk', 'probe', 'model'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    try:
        if args.command == 'verify':
            verify(args, args.preflight, args.name)
            # No outcomes, timing or request-count aggregates before review.
            print(json.dumps({'terminal_evidence_verified': True, 'sessions': 40,
                              'workflow_efficacy_established': False, 'release_qualified': False}))
        else:
            if not args.proof or not args.output:
                parser.error('analyze requires the retained --proof and a new private --output')
            output = args.output.resolve()
            if output.is_relative_to(intake.ROOT):
                parser.error('Write the full analysis privately before a reviewed aggregate export')
            result = analyze(args, args.proof)
            shared.new_json(output, result)
            print(json.dumps({'stage_gate_passed': result['stage_gate_passed'], 'release_gate_passed': False}))
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, 'Context analysis refused: ' + str(error) + '\n')


if __name__ == '__main__': main()
