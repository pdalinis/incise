"""Public synthetic diagnostic controls against the exact V43 frozen oracle."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import io
import json
import sys
import types
import unittest

parser = argparse.ArgumentParser(description=__doc__)
for name in ('support-repo', 'frozen-repo', 'method', 'out'):
    parser.add_argument('--' + name, type=Path, required=True)
args = parser.parse_args()
SUPPORT, FROZEN, METHOD, OUT = args.support_repo, args.frozen_repo, args.method, args.out
assert not OUT.exists(), 'A fresh qualification directory is required.'
OUT.mkdir(mode=0o700)
sys.dont_write_bytecode = True
sys.path.insert(0, str(FROZEN / 'bench'))
import bound_catalog_original_review_v43 as review
import bound_catalog_original_effects_v43 as effects


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


method = module('v43_diagnostic_method', METHOD)
native = module('v43_native_controls', SUPPORT / 'bench/constant_catalog_prefix_native_v41.py')
inspection_path = SUPPORT / 'bench/qualify_constant_catalog_prefix_inspections_v41.py'
original = inspection_path.read_text()
changes = {
    "Path('/private/tmp/incise-lfm3-constant-catalog-system-refs-v40-20261123')": "Path(" + repr(str(FROZEN)) + ")",
    'import constant_catalog_original_effects_v41 as effects': 'import bound_catalog_original_effects_v43 as effects',
}
adapted = original
for old, new in changes.items():
    assert adapted.count(old) == 1
    adapted = adapted.replace(old, new)
inspection_tests = types.ModuleType('v43_inspection_tests')
inspection_tests.__file__ = str(inspection_path)
exec(compile(adapted, str(inspection_path), 'exec'), vars(inspection_tests))
native_tests = module('v43_native_tests', SUPPORT / 'bench/qualify_constant_catalog_prefix_native_v41.py')


def unrelated_verifier(out, dest, stage):
    return None


class TransformTests(unittest.TestCase):
    def test_all_other_frozen_statements_and_original_functions_are_unchanged(self):
        functions = review.verify, effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section
        generated, proof = method.build(review, native, dict(public_synthetic=True))
        self.assertIsNot(generated, review.verify)
        self.assertTrue(proof['all_other_statements_identical'])
        self.assertEqual(proof['changed_assertions'], 1)
        self.assertEqual(functions, (review.verify, effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section))

    def test_unrecognized_verifier_cannot_be_adapted(self):
        fake = types.SimpleNamespace(verify=unrelated_verifier)
        with self.assertRaises(AssertionError):
            method.build(fake, native, {})


suite = unittest.TestSuite()
for target in (inspection_tests.InspectionTests, native_tests.NativeTests, TransformTests):
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(target))
with (OUT / 'qualification.log').open('x') as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
proof = dict(tests=result.testsRun, errors=len(result.errors), failures=len(result.failures),
    success=result.wasSuccessful(), source_hashes={str(p): method.sha(p) for p in (
        Path(__file__), METHOD, Path(review.__file__), Path(effects.__file__),
        Path(effects.oracle.__file__), inspection_path, Path(native_tests.__file__),
        Path(native.__file__), SUPPORT / 'bench/constant_catalog_prefix_inspections_v41.py')},
    adapted_test_source_sha256=hashlib.sha256(adapted.encode()).hexdigest(),
    test_adaptations_only=['frozen repository path', 'effects module name'],
    actual_model_outputs_reviewed=0, model_generations=0, release_qualified=False)
method.save(OUT / 'qualification.json', proof)
print(json.dumps({k: v for k, v in proof.items() if k != 'source_hashes'}))
assert result.wasSuccessful()
