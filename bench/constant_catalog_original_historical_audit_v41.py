"""Read-only admission of a closed V41 cohort, independent of today's clock.

This adapter does not patch the collector or its live admission function.
The frozen factual, policy, effect, native-parser and decision code is reused.
Every action adds a separate provenance receipt; existing evidence is immutable.
No model generation is reachable through this command's action surface.
"""
import argparse
import datetime
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
EXPECTED_MANIFEST_SHA256 = "d9e9f7db9c6b5c77e8168358bc03bd5a61a185d493b6b26953aad94d72c9d2c3"
EXPECTED_INTAKE_REFRESH_SHA256 = '309bda74c455c393b037b963dd34be641ecc6da77e18d12055e6fcb40ad5792c'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def modules(root):
    sys.path.insert(0, str(root/'bench'))
    study = importlib.import_module('constant_catalog_original_live_v41')
    review = importlib.import_module('constant_catalog_original_review_v41')
    decide = importlib.import_module('constant_catalog_original_decide_v41')
    assert study.ROOT.resolve() == root.resolve()
    expected = root/'bench'
    for module in (study, review, decide):
        assert Path(module.__file__).resolve().parent == expected.resolve()
    return study, review, decide


def historical_admission(study, out, stage):
    # A missing/partial cohort fails before any individual outcomes are read.
    data = load(out/f'stage-{stage}.json')
    assert stage in (1, 2) and len(data['rows']) == 40, 'A closed forty-attempt cohort is required.'
    assert sha(out/'manifest.json') == EXPECTED_MANIFEST_SHA256, 'Different frozen study manifest.'
    plan, manifest = load(study.PLAN), load(out/'manifest.json')
    assert sha(study.PLAN) == manifest['plan_sha256']
    assert study.source_registry() == manifest['sources'], 'Frozen collected source changed.'
    assert study.dependency_registry() == manifest['dependencies'], 'Frozen replay dependencies changed.'
    assert study.parent_environment() == manifest['parent_environment']
    study.package_guard()
    assert load(study.PUBLIC)['manifest_sha256'] == sha(out/'manifest.json')
    controls = load(study.CONTROLS)
    assert controls['manifest_sha256'] == sha(out/'manifest.json') and controls['all_controls_pass']
    for path, digest in manifest['external'].items():
        assert sha(path) == digest, 'A frozen external binding changed.'
    for capsule in manifest['capsules'].values():
        assert sha(capsule['path']) == capsule['sha256'], 'A frozen first request changed.'
    assert study.model_identity(Path(plan['runtime']['model'])) == manifest['model_stat']
    assert sha(out/'review-policy.json') == manifest['review_policy_sha256']
    work = Path(manifest['work'])
    _, pack = study.intake.load_prepared(work)  # Includes the complete sealed snapshot, not live origin files.
    commitment = study.intake.commitment(work)
    assert commitment['intake_commitment'] == plan['population']['intake_commitment']
    assert commitment['task_pack_commitment'] == plan['population']['task_pack_commitment']
    assert sha(work/'intake-refresh-v19.json') == EXPECTED_INTAKE_REFRESH_SHA256, 'Recorded day metadata changed.'
    expected = [(task['id'], arm) for n, task in enumerate(pack['tasks'])
                for arm in (('candidate', 'control') if (n+stage) % 2 else ('control', 'candidate'))]
    assert [(row['task_id'], row['condition']) for row in data['rows']] == expected
    assert data['plan_sha256'] == sha(study.PLAN)
    assert data['manifest_sha256'] == sha(out/'manifest.json')
    assert data['preflight_controls_sha256'] == sha(study.CONTROLS)
    seed = plan['seeds']['stage1' if stage == 1 else 'stage2_only_if_stage1_passes']
    assert data['seed'] == seed
    for row in data['rows']:
        assert row['mode'] == 'live' and row['seed'] == seed
        trace = Path(row['trace_dir'])
        assert load(trace/'collection-row.json') == row
        result = load(trace/'result.json')
        assert result['cpu_scripted'] is False and result['scripted_prefix_requests'] == 0
        assert result['model_requests'] == result['recorded_requests'] == row['model_requests'] == row['recorded_requests']
        assert load(trace/'cleanup.json')['idle'] is True
        request = load(trace/'input.json')
        assert request['mode'] == 'live' and request['endpoint'] == 'http://127.0.0.1:8082/v1'
        assert not any(key in request for key in ('mockCalls', 'prefixCalls', 'prefixCount', 'rubric', 'goldens', 'expected_files', 'tasks'))
    # Deliberately absent: today's date == the recorded intake date, and
    # today's live vault == the sealed historical snapshot. The collector
    # checked both before and after every row. Offline replay checks the
    # unchanged snapshot and actual captured source/runtime/effects instead.
    return data, work, pack


def method_identity(study, review, decide):
    paths = [Path(__file__), Path(study.__file__), Path(review.__file__), Path(decide.__file__),
             Path(review.bindings.__file__), Path(review.__file__).with_name('constant_catalog_original_effects_v41.py')]
    return {str(path.resolve()): sha(path) for path in paths}


def immutable_evidence(out, stage):
    work = Path(load(out/'manifest.json')['work'])
    files = [out/name for name in ('manifest.json', 'review-policy.json', 'server-props.json', 'slots-before.json', f'stage-{stage}.json')]
    files += [work/name for name in ('tasks.json', 'snapshot-manifest.json', 'intake-seal.json', 'intake-refresh-v19.json')]
    for folder in (out/'first-requests', out/'qualification', out/f'stage-{stage}', work/'snapshot'):
        for path in folder.rglob('*'):
            assert not path.is_symlink(), 'Historical evidence acquired a symlink.'
            if path.is_file():
                files.append(path)
    return {str(path.resolve()): sha(path) for path in files}


def evidence_digest(evidence):
    return hashlib.sha256(json.dumps(evidence, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def require_receipt(path, identities, stage, required_bindings, evidence):
    receipt = load(path)
    assert receipt['method_sources'] == identities, 'Historical audit method changed.'
    assert receipt['stage'] == stage, 'Receipt belongs to another stage.'
    assert receipt['model_payloads_changed'] is False and receipt['original_collector_unmodified'] is True
    assert receipt['scoring_rules_unchanged'] is True
    assert type(receipt['model_generations_by_auditor']) is int and receipt['model_generations_by_auditor'] == 0
    assert receipt['immutable_evidence_files'] == len(evidence) and receipt['immutable_evidence_sha256'] == evidence_digest(evidence), 'Raw evidence changed between review phases.'
    required = {str(Path(p).resolve()) for p in required_bindings}
    assert required <= set(receipt['bound_files']), 'Receipt does not bind the current artifacts.'
    for name, digest in receipt['bound_files'].items():
        assert sha(name) == digest, 'Historical audit receipt binding changed.'
    return receipt


def receipt(path, identities, out, stage, bindings, evidence):
    assert immutable_evidence(out, stage) == evidence, 'An existing raw evidence file changed during audit.'
    save(path, dict(schema_version=1, action=path.stem, audit_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        actual_audit_local_day=subprocess.check_output(['date', '+%F'], text=True).strip(),
        recorded_intake_day=load(Path(load(out/'manifest.json')['work'])/'intake-refresh-v19.json')['new_date'],
        model_payloads_changed=False, model_generations_by_auditor=0, original_collector_unmodified=True,
        scoring_rules_unchanged=True, stage=stage, method_sources=identities,
        immutable_evidence_files=len(evidence), immutable_evidence_sha256=evidence_digest(evidence),
        bound_files={str(Path(p).resolve()): sha(p) for p in bindings},
        scope='Historical closed-cohort artifact admission replaces only live current-day/origin-file admission. Frozen source/dependency/package/checkpoint/capsule/snapshot and recorded runtime/parser/source/effect/scoring checks remain. No live admission is relaxed.'))


def run(args):
    study, review, decide = modules(args.frozen_repo)
    original_live_admission, original_collect = study.verify_frozen, study.collect
    identities = method_identity(study, review, decide)
    # Only the review process's admission entry changes. Collector functions
    # remain the original objects and no collecting command is exposed here.
    def stage_rows(out, stage):
        return historical_admission(study, out, stage)
    review.stage_rows = stage_rows
    historical_admission(study, args.out, args.stage)
    evidence = immutable_evidence(args.out, args.stage)
    common = [args.out/'manifest.json', args.out/f'stage-{args.stage}.json', study.PLAN, study.PUBLIC, study.CONTROLS]
    assert args.action in ('verify', 'packets', 'seal-facts', 'seal-policy', 'analyze')
    directory = args.dest if args.action in ('verify', 'packets') else args.directory
    assert directory is not None and not directory.resolve().is_relative_to(args.out.resolve()), 'Review output must stay outside the original evidence pool.'
    if args.action == 'verify':
        review.verify(args.out, args.dest, args.stage)
        receipt(args.dest/'historical-audit-binding.json', identities, args.out, args.stage, [*common, args.dest/'proof.json'], evidence)
    elif args.action == 'packets':
        require_receipt(args.proof_dir/'historical-audit-binding.json', identities, args.stage, [*common, args.proof_dir/'proof.json'], evidence)
        review.packets(args.out, args.proof_dir, args.dest, args.stage)
        receipt(args.dest/'historical-packets-binding.json', identities, args.out, args.stage,
                [*common, args.dest/'manifest.json', args.proof_dir/'historical-audit-binding.json'], evidence)
    else:
        require_receipt(args.directory/'historical-packets-binding.json', identities, args.stage, [*common, args.directory/'manifest.json'], evidence)
        if args.action == 'seal-facts':
            decide.seal_facts(args.out, args.directory, args.judgments, args.stage)
            bindings = [args.directory/'facts-sealed.json', args.directory/'historical-packets-binding.json']
        elif args.action == 'seal-policy':
            require_receipt(args.directory/'historical-seal-facts-binding.json', identities, args.stage, [*common, args.directory/'facts-sealed.json', args.directory/'historical-packets-binding.json'], evidence)
            decide.seal_policy(args.out, args.directory, args.judgments, args.stage)
            bindings = [args.directory/'policy-sealed.json', args.directory/'historical-seal-facts-binding.json']
        else:
            require_receipt(args.directory/'historical-seal-policy-binding.json', identities, args.stage, [*common, args.directory/'policy-sealed.json', args.directory/'historical-seal-facts-binding.json'], evidence)
            require_receipt(args.proof_dir/'historical-audit-binding.json', identities, args.stage, [*common, args.proof_dir/'proof.json'], evidence)
            decide.analyze(args.out, args.directory, args.proof_dir, args.stage)
            bindings = [args.directory/'analysis.json', args.directory/'historical-seal-policy-binding.json',
                        args.proof_dir/'historical-audit-binding.json']
        receipt(args.directory/f'historical-{args.action}-binding.json', identities, args.out, args.stage, [*common, *bindings], evidence)
    assert study.verify_frozen is original_live_admission and study.collect is original_collect


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['verify', 'packets', 'seal-facts', 'seal-policy', 'analyze'])
    parser.add_argument('--frozen-repo', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stage', type=int, choices=[1, 2], default=1)
    parser.add_argument('--dest', type=Path)
    parser.add_argument('--proof-dir', type=Path)
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--judgments', type=Path)
    run(parser.parse_args())
