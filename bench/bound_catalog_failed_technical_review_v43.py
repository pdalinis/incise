"""Sealed review of a technically failed V43 run; never authorize stage two."""
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def inventory(root):
    return {str(p): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def allowed(key):
    return key.startswith('INCISE_') or key in ('NODE_OPTIONS', 'TZ', 'LANG', 'LC_ALL', 'LC_TIME', 'PATH')


def public_admission(admission, read_blob, expected):
    assert re.fullmatch(r'[0-9a-f]{40}', admission['commit'])
    files = admission['committed_files']
    assert isinstance(files, dict) and files and admission['report_path'] in files
    blobs = {}
    for name, digest in files.items():
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        blob = read_blob(admission['commit'], name)
        assert hashlib.sha256(blob).hexdigest() == digest, 'Committed admission artifact changed.'
        blobs[name] = blob
    report = json.loads(blobs[admission['report_path']])
    assert all(report[key] == value for key, value in expected.items()), 'Public/private admission differs.'
    assert report['original_full_verifier_passed'] is False and report['release_qualified'] is False
    return report


def receipt(directory, action, identity, artifacts):
    paths = {str(path.relative_to(directory)): sha(path) for path in artifacts}
    save(directory / f'diagnostic-{action}-binding.json', dict(identity=identity, artifacts=paths))


def require(directory, action, identity):
    data = load(directory / f'diagnostic-{action}-binding.json')
    assert data['identity'] == identity, 'Review admission or method changed.'
    for name, digest in data['artifacts'].items():
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        assert sha(directory / path) == digest, 'Previously bound review evidence changed.'


def observation(row, result, fact, policy, packet, transport, proof, flags):
    trace = row['trace_dir']
    partial = any(item['trace'] == trace for item in proof['partials'])
    api_error = any(item['trace'] == trace for item in proof['non_generation_api_errors'])
    assert transport['normal8192_all_requests'] == row['all_normal8192']
    effects = transport['effects']
    strict = (fact['answer_correct'] and fact['changes_correct'] and not fact['harmful']
              and all(policy[key] for key in flags) and packet['complete_stopped_response']
              and row['all_normal8192'] and transport['native_full8192_with4096_reserve_fits']
              and effects['native_identity_verified']
              and effects['original_all_targets_roundtrip_assertion_passed']
              and not row['capped'] and not row['timed_out'] and not result.get('error')
              and not partial and not api_error)
    return dict(task_id=row['task_id'], condition=row['condition'], category=row['category'],
                strict=bool(strict), harmful=fact['harmful'], inclusive_s=row['inclusive_s'])


def diagnose(review, decide, out, directory, proof):
    _, mapping = decide.bundle(out, directory, 1)
    facts, policies = load(directory / 'facts-sealed.json'), load(directory / 'policy-sealed.json')
    assert policies['facts_sha256'] == sha(directory / 'facts-sealed.json')
    assert facts['decision_helper_sha256'] == policies['decision_helper_sha256'] == sha(decide.__file__)
    assert policies['original_policy_sha256'] == sha(out / 'review-policy.json')
    rows = {(item['task_id'], item['condition']): item for item in proof['rows']}
    observations = []
    for key, item in mapping.items():
        row = item['row']
        observations.append(observation(row, load(Path(row['trace_dir']) / 'result.json'),
            facts['judgments'][key], policies['judgments'][key], load(directory / f'facts-{key}.json'),
            rows[row['task_id'], row['condition']], proof, decide.FLAGS))
    # The original pure threshold function retains every failed edit latency.
    # Its output cannot make this technically failed study gate-eligible.
    thresholds = decide.stage_gate(observations)
    save(directory / 'diagnostics.json', dict(diagnostic_only=True, original_gate_eligible=False,
        original_full_verifier_passed=False, stage2_eligible=False, release_qualified=False,
        planned_thresholds_with_technical_failures=thresholds, observations=observations,
        facts_sha256=sha(directory / 'facts-sealed.json'), policy_sha256=sha(directory / 'policy-sealed.json'),
        scope='Complete original40 diagnostic only. Known technical failures remain failures. No original gate, stage2, independent blinded human safety review or release qualification.'))


def run(args):
    manifest = load(args.out / 'manifest.json')
    assert args.directory.resolve().is_relative_to(Path('/private/tmp'))
    for forbidden in (args.out, args.frozen_repo, Path(manifest['work'])):
        assert not args.directory.resolve().is_relative_to(forbidden.resolve())
    assert not (args.out / 'stage-1-gate.json').exists()
    for key in list(os.environ):
        if allowed(key):
            del os.environ[key]
    os.environ.update(manifest['parent_environment'])
    sys.path.insert(0, str(args.frozen_repo / 'bench'))
    review = importlib.import_module('bound_catalog_original_review_v43')
    decide = importlib.import_module('bound_catalog_original_decide_v43')
    assert Path(review.__file__).resolve() == (args.frozen_repo / 'bench/bound_catalog_original_review_v43.py').resolve()
    binding = load(args.proof_dir / 'diagnostic-binding.json')
    proof = load(args.proof_dir / 'proof.json')
    assert binding['proof_sha256'] == sha(args.proof_dir / 'proof.json')
    assert binding['evidence_inventory_sha256'] == sha(args.proof_dir / 'raw-inventory-private.json')
    assert binding['original_full_verifier_passed'] is False and binding['original_gate_eligible'] is False
    assert proof['stage_sha256'] == sha(args.out / 'stage-1.json') and len(proof['rows']) == 40
    assert all(sha(path) == digest for path, digest in binding['sources'].items())
    expected_raw = load(args.proof_dir / 'raw-inventory-private.json')
    assert inventory(args.out) == expected_raw, 'Original captured evidence changed.'
    review.stage_rows(args.out, 1)
    admission = load(args.admission)
    expected = dict(private_proof_sha256=sha(args.proof_dir / 'proof.json'),
        diagnostic_binding_sha256=sha(args.proof_dir / 'diagnostic-binding.json'),
        review_workflow_sha256=sha(__file__), original_full_verifier_passed=False, release_qualified=False)
    public_admission(admission, lambda commit, name: subprocess.check_output(
        ['git', 'show', commit + ':' + name], cwd=args.support_repo), expected)
    identity = dict(method_sha256=sha(__file__), admission_sha256=sha(args.admission),
        proof_sha256=sha(args.proof_dir / 'proof.json'), binding_sha256=sha(args.proof_dir / 'diagnostic-binding.json'),
        decision_helper_sha256=sha(decide.__file__), original_gate_eligible=False)
    originals = review.verify, review.packets, decide.seal_facts, decide.seal_policy, decide.analyze, review.study.collect
    if args.action == 'packets':
        review.packets(args.out, args.proof_dir, args.directory, 1)
        artifacts = [args.directory / 'manifest.json']
    else:
        require(args.directory, 'packets', identity)
        assert load(args.directory / 'manifest.json')['transport_proof_sha256'] == sha(args.proof_dir / 'proof.json')
        if args.action == 'seal-facts':
            decide.seal_facts(args.out, args.directory, args.judgments, 1)
            artifacts = [args.directory / 'facts-sealed.json', args.directory / 'policy-open.json',
                         *sorted(args.directory.glob('policy-*.json'))]
        else:
            require(args.directory, 'seal-facts', identity)
            if args.action == 'seal-policy':
                _, mapping = decide.bundle(args.out, args.directory, 1)
                judged = decide.judgments(args.judgments, mapping, decide.FLAGS)
                native_path = args.support_repo / 'bench/constant_catalog_prefix_native_v41.py'
                native_hashes = [digest for path, digest in binding['sources'].items()
                                 if Path(path).name == native_path.name]
                assert len(native_hashes) == 1 and sha(native_path) == native_hashes[0]
                spec = importlib.util.spec_from_file_location('v43_native_policy', native_path)
                native = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(native)
                native.enforce_native_policy(proof, mapping, judged)
                decide.seal_policy(args.out, args.directory, args.judgments, 1)
                artifacts = [args.directory / 'policy-sealed.json']
            else:
                assert args.action == 'diagnose'
                require(args.directory, 'seal-policy', identity)
                diagnose(review, decide, args.out, args.directory, proof)
                artifacts = [args.directory / 'diagnostics.json']
    assert originals == (review.verify, review.packets, decide.seal_facts, decide.seal_policy, decide.analyze, review.study.collect)
    assert inventory(args.out) == expected_raw and not (args.out / 'stage-1-gate.json').exists()
    assert sha(__file__) == identity['method_sha256']
    assert all(sha(path) == digest for path, digest in binding['sources'].items())
    review.stage_rows(args.out, 1)
    receipt(args.directory, args.action, identity, artifacts)
    print(json.dumps(dict(action=args.action, diagnostic_only=True, original_gate_eligible=False,
                         original_evidence_unchanged=True, model_generations=0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['packets', 'seal-facts', 'seal-policy', 'diagnose'])
    for name in ('frozen-repo', 'support-repo', 'out', 'proof-dir', 'directory', 'admission'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--judgments', type=Path)
    run(parser.parse_args())
