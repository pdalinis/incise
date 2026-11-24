"""Record failed inspection/native checks without granting release eligibility.

Only the unchanged frozen oracle replays writes. No inference or call repair.
"""
import argparse
import ast
import copy
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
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


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def allowed(key):
    return key.startswith('INCISE_') or key in ('NODE_OPTIONS', 'TZ', 'LANG', 'LC_ALL', 'LC_TIME', 'PATH')


def build(review, native, identity):
    original = ast.parse(inspect.getsource(review.verify))
    changed = copy.deepcopy(original)
    function = changed.body[0]
    expected = ast.parse("assert len(parsed)==len(cases)and all('error'not in p and p.get('same_calls_as_delivered')for p in parsed)").body[0]
    matches = [i for i, item in enumerate(function.body) if ast.dump(item) == ast.dump(expected)]
    assert len(matches) == 1, 'Original final native assertion changed.'
    native_index = matches[0]
    native_nodes = ast.parse('native_failures=classify_native(cases,parsed)\nannotate_rows(rows,native_failures)').body
    function.body[native_index:native_index + 1] = native_nodes
    expected_save = ast.parse("save(dest/'proof.json',proof)").body[0]
    matches = [i for i, item in enumerate(function.body) if ast.dump(item) == ast.dump(expected_save)]
    assert len(matches) == 1
    proof_index = matches[0]
    proof_nodes = ast.parse("""proof.update(diagnostic_only=True, original_gate_eligible=False,
        original_full_verifier_passed=False, release_qualified=False,
        diagnostic_method=diagnostic_identity,
        native_identity_all_verified=not native_failures,
        native_identity_verified_cases=len(cases)-len(native_failures),
        native_identity_failures=native_failures,
        scope='Diagnostic recorded transport/runtime/effect replay with known failed inspection or native checks. Original strict audit failed. No task, comparative-effect, stage2 or release claim.')""").body
    function.body[proof_index:proof_index] = proof_nodes
    # Remove exactly the declared additions and restore the original assertion.
    # Every other frozen statement, including write replay, must be identical.
    restored = copy.deepcopy(changed)
    del restored.body[0].body[proof_index:proof_index + len(proof_nodes)]
    restored.body[0].body[native_index:native_index + len(native_nodes)] = [copy.deepcopy(expected)]
    assert ast.dump(restored) == ast.dump(original), 'Undeclared verifier change.'
    namespace = dict(vars(review), classify_native=native.classify_native,
                     annotate_rows=native.annotate_rows, diagnostic_identity=identity)
    ast.fix_missing_locations(changed)
    exec(compile(changed, '<declared-v43-diagnostic-verifier>', 'exec'), namespace)
    return namespace['verify'], dict(original_ast_sha256=hashlib.sha256(ast.dump(original).encode()).hexdigest(),
        diagnostic_ast_sha256=hashlib.sha256(ast.dump(changed).encode()).hexdigest(),
        all_other_statements_identical=True, changed_assertions=1,
        original_native_assertion=ast.unparse(expected), source=ast.unparse(changed))


def run(args):
    assert args.dest.resolve().is_relative_to(Path('/private/tmp'))
    manifest = load(args.out / 'manifest.json')
    for forbidden in (args.out, args.frozen_repo, Path(manifest['work'])):
        assert not args.dest.resolve().is_relative_to(forbidden.resolve())
    assert not args.dest.exists()
    plan = load(args.plan)
    assert plan['method_sha256'] == sha(__file__)
    assert plan['manifest_sha256'] == sha(args.out / 'manifest.json')
    assert plan['stage_sha256'] == sha(args.out / 'stage-1.json')
    assert plan['strict_runner_result_sha256'] == sha(args.strict_runner / 'result.json')
    strict, strict_identity = load(args.strict_runner / 'result.json'), load(args.strict_runner / 'identity.json')
    assert strict['exit_code'] != 0 and strict['proof_exists'] is False
    assert strict['method_unchanged'] and strict['manifest_unchanged']
    assert strict['log_sha256'] == sha(args.strict_runner / 'audit.log')
    assert strict_identity['manifest_sha256'] == sha(args.out / 'manifest.json')
    for key in list(os.environ):
        if allowed(key):
            del os.environ[key]
    os.environ.update(manifest['parent_environment'])
    sys.path.insert(0, str(args.frozen_repo / 'bench'))
    review = importlib.import_module('bound_catalog_original_review_v43')
    effects = importlib.import_module('bound_catalog_original_effects_v43')
    assert Path(review.__file__).resolve() == (args.frozen_repo / 'bench/bound_catalog_original_review_v43.py').resolve()
    assert Path(effects.oracle.__file__).resolve() == (args.frozen_repo / 'bench/incise_ops.py').resolve()
    assert strict_identity['method_sha256'] == sha(review.__file__)
    inspection = module('v43_diagnostic_inspections', args.support_repo / 'bench/constant_catalog_prefix_inspections_v41.py')
    native = module('v43_diagnostic_native', args.support_repo / 'bench/constant_catalog_prefix_native_v41.py')
    methods = {str(Path(p).resolve()): sha(p) for p in (
        __file__, args.plan, review.__file__, effects.__file__, effects.oracle.__file__,
        inspection.__file__, native.__file__, args.strict_runner / 'result.json')}
    identity = dict(sources=methods, plan_sha256=sha(args.plan), diagnostic_only=True,
                    original_gate_eligible=False, original_full_verifier_passed=False)
    before = {str(p): sha(p) for p in sorted(args.out.rglob('*')) if p.is_file()}
    stage, _, _ = review.stage_rows(args.out, 1)
    assert len(stage['rows']) == 40 and stage['seed'] == 2419
    original_methods = (review.verify, effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section)
    verifier, transform = build(review, native, identity)
    with inspection.InspectionAccounting(effects) as accounting:
        verifier(args.out, args.dest, 1)
    summary = accounting.summary()
    assert len(summary['traces']) == 40 and summary['unusable_target_observations'] > 0
    assert summary['original_all_targets_roundtrip_assertion_passed'] is False
    assert original_methods == (review.verify, effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section)
    assert before == {str(p): sha(p) for p in sorted(args.out.rglob('*')) if p.is_file()}
    assert all(sha(path) == value for path, value in methods.items())
    review.stage_rows(args.out, 1)
    save(args.dest / 'inspection-defects.json', summary)
    save(args.dest / 'transformation.json', transform)
    save(args.dest / 'raw-inventory-private.json', before)
    save(args.dest / 'diagnostic-binding.json', dict(**identity, original_evidence_unchanged=True,
        evidence_files=len(before), evidence_inventory_sha256=sha(args.dest / 'raw-inventory-private.json'),
        proof_sha256=sha(args.dest / 'proof.json'), inspection_defects_sha256=sha(args.dest / 'inspection-defects.json'),
        transformation_sha256=sha(args.dest / 'transformation.json'), model_generations=0,
        original_methods_unchanged=True, release_qualified=False))
    assert not (args.out / 'stage-1-gate.json').exists()
    print(json.dumps(dict(diagnostic_completed=True, requests=load(args.dest / 'proof.json')['byte_audited_requests'],
        unusable_target_observations=summary['unusable_target_observations'],
        original_full_verifier_passed=False, original_gate_eligible=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('frozen-repo', 'support-repo', 'out', 'dest', 'plan', 'strict-runner'):
        parser.add_argument('--' + name, type=Path, required=True)
    run(parser.parse_args())
