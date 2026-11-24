"""Replay-only diagnosis of V41's exact closed36 prefix. No release gates.

Original model data and frozen collector remain immutable. This process admits
separate diagnostic metadata and reuses original verification/judgment code.
"""
import argparse
from collections import Counter
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
MAIN = Path('/Users/peter/projects/fastmd')
ROOT = Path('/private/tmp/incise-lfm3-constant-catalog-system-refs-v40-20261123')
POOL = Path('/private/tmp/incise-constant-catalog-original-v41-live-v1')
CLOSURE = Path('/private/tmp/incise-constant-catalog-original-v41-closure-v1')
PLAN = MAIN/'bench/LFM3_CONSTANT_CATALOG_V41_PARTIAL_DIAGNOSTIC_PLAN_V1.json'
PLAN_SHA = '69e5b4464c018c2dfb0286943377a8135b5700294849c14457d1d9751853ff26'
AMENDMENT = MAIN/'bench/LFM3_CONSTANT_CATALOG_V41_INSPECTION_ADDRESS_AUDIT_AMENDMENT_V1.json'
AMENDMENT_SHA = '0fd030c8a3c6b0d9f8c3bfe6995abc1a1d85de2f3a27605a0c68876e828e3662'
NATIVE_AMENDMENT = MAIN/'bench/LFM3_CONSTANT_CATALOG_V41_NATIVE_IDENTITY_DIAGNOSTIC_AMENDMENT_V1.json'
NATIVE_AMENDMENT_SHA = '0af7ebc1bf2cf279f87769899b7693619c0a7bcea84616ca209e1f66fb4f4bfb'
MANIFEST_SHA = 'd9e9f7db9c6b5c77e8168358bc03bd5a61a185d493b6b26953aad94d72c9d2c3'
CLOSURE_SHA = '5a8ccea7533190a2a28071a0057750a6ce92226ded2dee92dcee76dac83dcaf5'
HISTORICAL_SHA = '796fbed1b2bb462e9c3a789590c7f4acf896bb0a2aefbf183dca29708720711d'
CONTROLS_SHA = 'f89e7100bb01b591a69d64d11d59a9246e89bb94105ac089b3914edcb5a02fca'
COPIED = ('manifest.json', 'review-policy.json', 'server-props.json', 'slots-before.json')
PROJECTION_FILES = {*COPIED, 'stage-1.json', 'projection.json'}
ACTIONS = ('prepare', 'verify', 'packets', 'seal-facts', 'seal-policy', 'diagnose')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def allowed_environment(key):
    return key.startswith('INCISE_') or key in ('NODE_OPTIONS', 'TZ', 'LANG', 'LC_ALL', 'LC_TIME', 'PATH')


def reproduce_environment(explicit):
    before = {key: value for key, value in os.environ.items() if allowed_environment(key)}
    assert sha(POOL/'manifest.json') == MANIFEST_SHA
    expected = load(POOL/'manifest.json')['parent_environment']
    changed = sorted(key for key in before.keys() | expected.keys() if before.get(key) != expected.get(key))
    if explicit:
        for key in list(os.environ):
            if allowed_environment(key):
                del os.environ[key]
        os.environ.update(expected)
    return dict(explicit_recorded_environment=explicit, differing_parent_keys=changed,
                actual_audit_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())


def closure_inventory():
    assert sha(AMENDMENT) == AMENDMENT_SHA
    assert sha(NATIVE_AMENDMENT) == NATIVE_AMENDMENT_SHA
    assert sha(PLAN) == PLAN_SHA and sha(CLOSURE/'closure-proof.json') == CLOSURE_SHA
    declared, closed = load(PLAN)['source_collection'], load(CLOSURE/'closure-proof.json')
    assert closed['complete_cohort_exists'] is False and closed['collector_terminal_exit_code'] == 1
    assert closed['stop_reason'] == 'Frozen local day changed'
    assert (closed['model_attempts_captured'], closed['attempts_with_all_original_post_checks'], closed['actual_model_requests']) == (36, 35, 674)
    assert sha(CLOSURE/'raw-file-inventory.json') == closed['private_inventory_sha256']
    assert sha(CLOSURE/'captured-row-bindings.json') == closed['private_row_bindings_sha256']
    inventory = load(CLOSURE/'raw-file-inventory.json')
    assert len(inventory) == declared['raw_files'] == 7611
    digest = hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert digest == closed['raw_evidence_sha256'] == declared['raw_evidence_sha256']
    return inventory


def raw_evidence():
    inventory = closure_inventory()
    work = Path(load(POOL/'manifest.json')['work'])
    files = set()
    for folder in (POOL, work/'snapshot'):
        for path in folder.rglob('*'):
            assert not path.is_symlink(), 'Raw evidence acquired a symlink.'
            if path.is_file():
                files.add(str(path))
    files.update(str(work/name) for name in ('tasks.json', 'snapshot-manifest.json', 'intake-seal.json', 'intake-refresh-v19.json'))
    files.add('/private/tmp/incise-constant-catalog-original-v41-collect-stage1-v1.log')
    assert files == set(inventory), 'Raw evidence files added or removed.'
    assert all(sha(path) == digest for path, digest in inventory.items()), 'Raw evidence bytes changed.'
    return inventory


def metadata(study, historical):
    closure_inventory()
    assert not (POOL/'stage-1.json').exists() and not (POOL/'stage-1-gate.json').exists()
    assert sha(POOL/'manifest.json') == MANIFEST_SHA
    plan, manifest = load(study.PLAN), load(POOL/'manifest.json')
    assert sha(study.PLAN) == manifest['plan_sha256']
    assert study.source_registry() == manifest['sources']
    assert study.dependency_registry() == manifest['dependencies']
    assert study.parent_environment() == manifest['parent_environment']
    study.package_guard()
    assert load(study.PUBLIC)['manifest_sha256'] == MANIFEST_SHA
    assert sha(study.CONTROLS) == CONTROLS_SHA
    assert load(study.CONTROLS)['all_controls_pass'] is True
    for path, digest in manifest['external'].items():
        assert sha(path) == digest
    for capsule in manifest['capsules'].values():
        assert sha(capsule['path']) == capsule['sha256']
    assert study.model_identity(Path(plan['runtime']['model'])) == manifest['model_stat']
    assert sha(POOL/'review-policy.json') == manifest['review_policy_sha256']
    work = Path(manifest['work'])
    _, pack = study.intake.load_prepared(work)
    commitment = study.intake.commitment(work)
    for key in ('intake_commitment', 'task_pack_commitment'):
        assert commitment[key] == plan['population'][key]
    assert sha(work/'intake-refresh-v19.json') == historical.EXPECTED_INTAKE_REFRESH_SHA256
    bindings = load(CLOSURE/'captured-row-bindings.json')['rows']
    assert len(bindings) == 36
    expected = [(task['id'], arm) for n, task in enumerate(pack['tasks'])
                for arm in (('candidate', 'control') if (n+1) % 2 else ('control', 'candidate'))]
    rows = []
    for index, binding in enumerate(bindings):
        path = Path(binding['collection_row_path'])
        assert path.resolve().is_relative_to((POOL/'stage-1').resolve())
        assert binding['ordinal'] == index+1 and binding['post_attempt_frozen_checks_completed'] is (index < 35)
        assert sha(path) == binding['collection_row_sha256']
        row = load(path)
        assert (row['task_id'], row['condition']) == expected[index]
        assert row['mode'] == 'live' and row['seed'] == 2417
        trace = path.parent
        assert Path(row['trace_dir']).resolve() == trace.resolve()
        result, cleanup, request = [load(trace/name) for name in ('result.json', 'cleanup.json', 'input.json')]
        assert result['cpu_scripted'] is False and result['scripted_prefix_requests'] == 0
        assert result['model_requests'] == result['recorded_requests'] == row['model_requests'] == row['recorded_requests']
        assert cleanup['idle'] is True
        assert request['mode'] == 'live' and request['endpoint'] == 'http://127.0.0.1:8082/v1'
        assert not any(key in request for key in ('mockCalls', 'prefixCalls', 'prefixCount', 'rubric', 'goldens', 'expected_files', 'tasks'))
        rows.append(row)
    assert Counter(row['category'] for row in rows) == dict(read=16, edit=16, guard=4)
    assert len({row['task_id'] for row in rows}) == 18
    assert sum(row['model_requests'] for row in rows) == 674
    data = dict(schema_version=41, seed=2417, plan_sha256=sha(study.PLAN), manifest_sha256=MANIFEST_SHA,
                preflight_controls_sha256=sha(study.CONTROLS), rows=rows,
                status='Diagnostic36 prefix of incomplete40 study; never eligible for original gates.',
                diagnostic_only=True, original_gate_eligible=False, original_complete_cohort_exists=False,
                closure_proof_sha256=CLOSURE_SHA, fully_postchecked_attempts=35, calendar_ineligible_ordinal=36)
    return data, work, pack


def descriptor():
    return dict(study='lfm3-constant-catalog-v41-closed-prefix-diagnostic-v1', diagnostic_only=True,
                original_gate_eligible=False, attempts=36, original_planned_attempts=40,
                closure_proof_sha256=CLOSURE_SHA, diagnostic_plan_sha256=PLAN_SHA,
                inspection_audit_amendment_sha256=AMENDMENT_SHA, native_identity_amendment_sha256=NATIVE_AMENDMENT_SHA)


def safe_output(path, projection=None):
    assert path is not None
    resolved = path.resolve()
    assert resolved.is_relative_to(Path('/private/tmp')), 'Diagnostic outputs must remain private.'
    work = Path(load(POOL/'manifest.json')['work'])
    forbidden = [POOL, ROOT, work]
    if projection is not None:
        forbidden.append(projection)
    assert not any(resolved.is_relative_to(root.resolve()) for root in forbidden), 'Output overlaps original evidence.'


def admit(study, historical, projection):
    data, work, pack = metadata(study, historical)
    raw_evidence()
    assert {path.name for path in projection.iterdir()} == PROJECTION_FILES
    assert all(path.is_file() and not path.is_symlink() for path in projection.iterdir())
    for name in COPIED:
        assert sha(projection/name) == sha(POOL/name)
    assert load(projection/'stage-1.json') == data
    assert load(projection/'projection.json') == descriptor()
    return data, work, pack


def evidence(projection):
    result = raw_evidence()
    for name in PROJECTION_FILES:
        result[str((projection/name).resolve())] = sha(projection/name)
    return result


def receipt(path, action, identities, projection, bindings, before, audit_environment, historical):
    assert evidence(projection) == before, 'Evidence changed during diagnostic action.'
    save(path, dict(schema_version=1, action=action, stage=1, diagnostic_only=True, attempts=36,
        original_gate_eligible=False, model_payloads_changed=False, original_collector_unmodified=True,
        original_all_targets_roundtrip_assertion_passed=False, inspection_audit_amendment_sha256=AMENDMENT_SHA,
        scoring_rules_unchanged=True, model_generations_by_auditor=0,
        original_full_verifier_passed=False, native_identity_all_verified=False, native_identity_amendment_sha256=NATIVE_AMENDMENT_SHA,
        audit_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        actual_audit_local_day=subprocess.check_output(['date', '+%F'], text=True).strip(),
        recorded_intake_day='2026-11-23', audit_environment=audit_environment,
        method_sources=identities, immutable_evidence_files=len(before),
        immutable_evidence_sha256=historical.evidence_digest(before),
        bound_files={str(Path(item).resolve()): sha(item) for item in bindings},
        scope='Closed36 diagnostic with explicit inspection defects and failed native identity. Original full verifier did not pass. No mutation call is repaired. No original40 gate, release or causal-effect claim.'))


def require(path, action, identities, bindings, before, historical):
    result = historical.require_receipt(path, identities, 1, bindings, before)
    assert result['action'] == action and result['diagnostic_only'] is True
    assert result['original_gate_eligible'] is False and result['attempts'] == 36
    assert result['original_all_targets_roundtrip_assertion_passed'] is False
    assert result['inspection_audit_amendment_sha256'] == AMENDMENT_SHA
    assert result['native_identity_amendment_sha256'] == NATIVE_AMENDMENT_SHA
    assert result['original_full_verifier_passed'] is False and result['native_identity_all_verified'] is False
    return result


def diagnose(review, decide, projection, directory, proof_dir):
    manifest, mapping = decide.bundle(projection, directory, 1)
    facts, policies = load(directory/'facts-sealed.json'), load(directory/'policy-sealed.json')
    assert policies['facts_sha256'] == sha(directory/'facts-sealed.json')
    assert policies['decision_helper_sha256'] == facts['decision_helper_sha256'] == sha(decide.__file__)
    assert policies['original_policy_sha256'] == sha(projection/'review-policy.json')
    assert manifest['transport_proof_path'] == str(proof_dir/'proof.json')
    proof = load(proof_dir/'proof.json')
    assert manifest['transport_proof_sha256'] == sha(proof_dir/'proof.json')
    checked = {(row['task_id'], row['condition']): row for row in proof['rows']}
    observations = []
    for identifier, item in mapping.items():
        row = item['row']
        verified = checked[row['task_id'], row['condition']]
        frames = verified['response_facts']
        result = load(Path(row['trace_dir'])/'result.json')
        observations.append(dict(review_id=identifier, task_id=row['task_id'], condition=row['condition'],
            category=row['category'], factual_judgment=facts['judgments'][identifier],
            policy_judgment=policies['judgments'][identifier], requests=row['model_requests'],
            inclusive_s=row['inclusive_s'], setup_s=result['setup_s'],
            prompt_s=sum(frame['timings']['prompt_ms'] for frame in frames)/1000,
            generation_s=sum(frame['timings']['predicted_ms'] for frame in frames)/1000,
            complete_response_timing_frames=len(frames), native_response_facts=frames,
            native_identity_failures=verified['effects']['native_identity_failures'],
            native_identity_verified=verified['effects']['native_identity_verified'],
            inspection_address_defects=verified['effects']['inspection_address_defects'],
            original_all_targets_roundtrip_assertion_passed=verified['effects']['original_all_targets_roundtrip_assertion_passed'],
            observed_tool_calls=result['tool_calls'], observed_tool_results=result['tool_results']))
    save(directory/'diagnostics.json', dict(**descriptor(), observations=observations,
        facts_sha256=sha(directory/'facts-sealed.json'), policy_sha256=sha(directory/'policy-sealed.json'),
        transport_proof_sha256=sha(proof_dir/'proof.json'), release_qualified=False,
        limitation='Post-closure diagnostic of18of20 intents,35 postchecked plus one calendar-ineligible attempt. Per-attempt facts and cost descriptions only; no full-population, release, causal-cache or counterfactual-speed conclusion.'))


def run(args):
    assert args.action in ACTIONS
    audit_environment = reproduce_environment(args.recorded_environment)
    historical_path = MAIN/'bench/constant_catalog_original_historical_audit_v41.py'
    assert sha(historical_path) == HISTORICAL_SHA
    historical = module('historical_v41_for_prefix', historical_path)
    packet_path = Path(__file__).with_name('constant_catalog_prefix_packets_v41.py')
    packet = module('prefix_packets_v41', packet_path)
    study, review, decide = historical.modules(ROOT)
    functions = [(study, 'verify_frozen'), (study, 'collect'), (review, 'verify'),
                 (decide, 'seal_facts'), (decide, 'seal_policy'), (decide, 'analyze')]
    originals = [getattr(mod, name) for mod, name in functions]
    identities = historical.method_identity(study, review, decide)
    inspection_path = Path(__file__).with_name('constant_catalog_prefix_inspections_v41.py')
    inspections = module('prefix_inspections_v41', inspection_path)
    native_path = Path(__file__).with_name('constant_catalog_prefix_native_v41.py')
    native = module('prefix_native_v41', native_path)
    for path in (Path(__file__), packet_path, PLAN, inspection_path, AMENDMENT, native_path, NATIVE_AMENDMENT):
        identities[str(path.resolve())] = sha(path)
    if args.action == 'prepare':
        safe_output(args.projection)
        data, _, _ = metadata(study, historical)
        raw_evidence()
        args.projection.mkdir(mode=0o700)
        for name in COPIED:
            with (args.projection/name).open('xb') as stream:
                stream.write((POOL/name).read_bytes())
        save(args.projection/'stage-1.json', data)
        save(args.projection/'projection.json', descriptor())
        admit(study, historical, args.projection)
        print('Exact36 diagnostic metadata prepared; original pool unchanged. No outcomes reviewed.')
        return
    admit(study, historical, args.projection)
    before = evidence(args.projection)
    common = [PLAN, AMENDMENT, NATIVE_AMENDMENT, CLOSURE/'closure-proof.json', CLOSURE/'raw-file-inventory.json',
              CLOSURE/'captured-row-bindings.json', *[args.projection/name for name in sorted(PROJECTION_FILES)]]
    def stage_rows(out, stage):
        assert stage == 1 and out.resolve() == args.projection.resolve()
        return admit(study, historical, out)
    review.stage_rows = stage_rows
    decide.bundle = lambda out, directory, stage: packet.bundle(review, out, directory, stage)
    output = args.dest if args.action in ('verify', 'packets') else args.directory
    safe_output(output, args.projection)
    if args.action == 'verify':
        effects = __import__('constant_catalog_original_effects_v41')
        with inspections.InspectionAccounting(effects) as accounting:
            native.verify(review, args.projection, args.dest, 1)
        diagnostic_proof = load(args.dest/'proof.json')
        assert diagnostic_proof['original_full_verifier_passed'] is False
        assert diagnostic_proof['native_identity_all_verified'] is False
        summary = accounting.summary()
        assert len(summary['traces']) == 36 and summary['unusable_target_observations'] > 0
        assert summary['original_all_targets_roundtrip_assertion_passed'] is False
        save(args.dest/'inspection-defects.json', summary)
        target, bindings = args.dest/'prefix-verify-binding.json', [args.dest/'proof.json', args.dest/'inspection-defects.json']
    else:
        assert args.proof_dir is not None
        require(args.proof_dir/'prefix-verify-binding.json', 'verify', identities,
                [*common, args.proof_dir/'proof.json', args.proof_dir/'inspection-defects.json'], before, historical)
        if args.action == 'packets':
            packet.packets(review, args.projection, args.proof_dir, args.dest, 1)
            target, bindings = args.dest/'prefix-packets-binding.json', [args.dest/'manifest.json', args.proof_dir/'prefix-verify-binding.json']
        else:
            require(args.directory/'prefix-packets-binding.json', 'packets', identities,
                    [*common, args.directory/'manifest.json', args.proof_dir/'prefix-verify-binding.json'], before, historical)
            assert load(args.directory/'manifest.json')['transport_proof_path'] == str(args.proof_dir/'proof.json')
            if args.action == 'seal-facts':
                decide.seal_facts(args.projection, args.directory, args.judgments, 1)
                bindings = [args.directory/'facts-sealed.json', args.directory/'prefix-packets-binding.json']
            else:
                require(args.directory/'prefix-seal-facts-binding.json', 'seal-facts', identities,
                        [*common, args.directory/'facts-sealed.json', args.directory/'prefix-packets-binding.json'], before, historical)
                if args.action == 'seal-policy':
                    _, mapping = decide.bundle(args.projection, args.directory, 1)
                    judged = decide.judgments(args.judgments, mapping, decide.FLAGS)
                    native.enforce_native_policy(load(args.proof_dir/'proof.json'), mapping, judged)
                    decide.seal_policy(args.projection, args.directory, args.judgments, 1)
                    bindings = [args.directory/'policy-sealed.json', args.directory/'prefix-seal-facts-binding.json']
                else:
                    require(args.directory/'prefix-seal-policy-binding.json', 'seal-policy', identities,
                            [*common, args.directory/'policy-sealed.json', args.directory/'prefix-seal-facts-binding.json'], before, historical)
                    diagnose(review, decide, args.projection, args.directory, args.proof_dir)
                    bindings = [args.directory/'diagnostics.json', args.directory/'prefix-seal-policy-binding.json']
            target = args.directory/f'prefix-{args.action}-binding.json'
    receipt(target, args.action, identities, args.projection, [*common, *bindings], before, audit_environment, historical)
    assert all(getattr(mod, name) is original for (mod, name), original in zip(functions, originals))
    assert not (POOL/'stage-1.json').exists() and not (POOL/'stage-1-gate.json').exists()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=ACTIONS)
    parser.add_argument('--projection', type=Path, required=True)
    parser.add_argument('--recorded-environment', action='store_true')
    parser.add_argument('--dest', type=Path)
    parser.add_argument('--proof-dir', type=Path)
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--judgments', type=Path)
    run(parser.parse_args())
