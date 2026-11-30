"""Actual metadata plus isolated negative controls; never score model outcomes."""
import ast
import copy
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

CODE = Path(__file__).with_name('constant_catalog_prefix_diagnostic_v41.py')
spec = importlib.util.spec_from_file_location('prefix_diagnostic', CODE)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
PROJECTION = Path('/private/tmp/incise-v41-prefix-diagnostic-projection-v3')


class ActualBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d.reproduce_environment(True)
        cls.h = d.module('prefix_test_historical', d.MAIN/'bench/constant_catalog_original_historical_audit_v41.py')
        cls.study, cls.review, cls.decide = cls.h.modules(d.ROOT)
        cls.data, cls.work, cls.pack = d.metadata(cls.study, cls.h)
        cls.inventory = d.raw_evidence()
        cls.manifest = d.load(d.POOL/'manifest.json')

    def cached_boundaries(self, stack):
        for name, value in [('source_registry', self.manifest['sources']),
                            ('dependency_registry', self.manifest['dependencies']),
                            ('parent_environment', self.manifest['parent_environment'])]:
            stack.enter_context(patch.object(self.study, name, return_value=value))
        stack.enter_context(patch.object(self.study, 'package_guard'))

    def test_actual_closed_metadata_and_projection_have_exact36_prefix(self):
        data, _, _ = d.admit(self.study, self.h, PROJECTION)
        self.assertEqual(data, self.data)
        self.assertEqual(len(data['rows']), 36)
        self.assertFalse(data['original_gate_eligible'])
        self.assertEqual(data['calendar_ineligible_ordinal'], 36)
        self.assertEqual(sum(row['model_requests'] for row in data['rows']), 674)

    def test_projection_count_order_duplicate_omission_and_eligibility_changes_refuse(self):
        changes = {
            'omission': lambda x: x['rows'].pop(),
            'duplicate': lambda x: x['rows'].append(copy.deepcopy(x['rows'][0])),
            'order': lambda x: x['rows'].reverse(),
            'replace': lambda x: x['rows'].__setitem__(0, copy.deepcopy(x['rows'][1])),
            'gate': lambda x: x.__setitem__('original_gate_eligible', True),
            'mode': lambda x: x.__setitem__('diagnostic_only', False),
            'postcheck': lambda x: x.__setitem__('fully_postchecked_attempts', 36),
            'clock': lambda x: x.__setitem__('calendar_ineligible_ordinal', None),
            'seed': lambda x: x.__setitem__('seed', 2418),
            'closure': lambda x: x.__setitem__('closure_proof_sha256', 'changed'),
        }
        with tempfile.TemporaryDirectory(prefix='incise-prefix-negative-') as temp:
            for index, (name, change) in enumerate(changes.items()):
                with self.subTest(name=name):
                    out = Path(temp)/str(index)
                    shutil.copytree(PROJECTION, out)
                    value = d.load(out/'stage-1.json')
                    change(value)
                    (out/'stage-1.json').write_text(json.dumps(value))
                    with patch.object(d, 'metadata', return_value=(self.data, self.work, self.pack)), \
                         patch.object(d, 'raw_evidence', return_value=self.inventory):
                        with self.assertRaises(AssertionError):
                            d.admit(self.study, self.h, out)

    def test_projection_provenance_source_copy_extra_file_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory(prefix='incise-prefix-negative-') as temp:
            for name in ('descriptor', 'source-copy', 'extra', 'symlink'):
                with self.subTest(name=name):
                    out = Path(temp)/name
                    shutil.copytree(PROJECTION, out)
                    if name == 'descriptor':
                        value = d.load(out/'projection.json'); value['attempts'] = 40
                        (out/'projection.json').write_text(json.dumps(value))
                    elif name == 'source-copy':
                        (out/'review-policy.json').write_text('{}')
                    elif name == 'extra':
                        (out/'unexpected').write_text('not admitted')
                    else:
                        (out/'server-props.json').unlink()
                        (out/'server-props.json').symlink_to(PROJECTION/'server-props.json')
                    with patch.object(d, 'metadata', return_value=(self.data, self.work, self.pack)), \
                         patch.object(d, 'raw_evidence', return_value=self.inventory):
                        with self.assertRaises(AssertionError):
                            d.admit(self.study, self.h, out)

    def test_closure_plan_manifest_controls_row_and_raw_byte_bindings_refuse(self):
        row = d.load(d.CLOSURE/'captured-row-bindings.json')['rows'][0]['collection_row_path']
        paths = [d.NATIVE_AMENDMENT, d.AMENDMENT, d.PLAN, d.CLOSURE/'closure-proof.json', d.CLOSURE/'raw-file-inventory.json',
                 d.CLOSURE/'captured-row-bindings.json', d.POOL/'manifest.json',
                 self.study.CONTROLS, Path(row)]
        original_sha = d.sha
        for path in paths:
            with self.subTest(path=path.name):
                with ExitStack() as stack:
                    self.cached_boundaries(stack)
                    stack.enter_context(patch.object(d, 'sha', side_effect=lambda p, bad=Path(path): 'changed' if Path(p) == bad else original_sha(p)))
                    with self.assertRaises(AssertionError):
                        d.metadata(self.study, self.h)
        request = next((d.POOL/'stage-1').rglob('request-*.json'))
        with patch.object(d, 'sha', side_effect=lambda p: 'changed' if Path(p) == request else original_sha(p)):
            with self.assertRaises(AssertionError):
                d.raw_evidence()

    def test_frozen_source_dependency_environment_package_checkpoint_and_snapshot_refuse(self):
        for name in ('source_registry', 'dependency_registry', 'parent_environment',
                     'package_guard', 'model_identity', 'load_prepared'):
            with self.subTest(name=name):
                with ExitStack() as stack:
                    self.cached_boundaries(stack)
                    target = self.study.intake if name == 'load_prepared' else self.study
                    if name in ('package_guard', 'load_prepared'):
                        stack.enter_context(patch.object(target, name, side_effect=AssertionError('isolated drift')))
                    else:
                        stack.enter_context(patch.object(target, name, return_value={'changed': 'changed'}))
                    with self.assertRaises(AssertionError):
                        d.metadata(self.study, self.h)

    def test_full40_historical_admission_still_refuses_original_and_projection(self):
        with self.assertRaises(FileNotFoundError):
            self.h.historical_admission(self.study, d.POOL, 1)
        with self.assertRaisesRegex(AssertionError, 'closed forty'):
            self.h.historical_admission(self.study, PROJECTION, 1)

    def test_original_rules_and_forbidden_actions_remain_unchanged(self):
        functions = [(self.study, 'collect'), (self.study, 'verify_frozen'),
                     (self.review, 'verify'), (self.decide, 'seal_facts'),
                     (self.decide, 'seal_policy'), (self.decide, 'analyze')]
        before = [getattr(mod, name) for mod, name in functions]
        with ExitStack() as stack:
            self.cached_boundaries(stack)
            stack.enter_context(patch.object(self.study, 'collect', side_effect=AssertionError('No inference')))
            d.metadata(self.study, self.h)
        self.assertTrue(all(getattr(mod, name) is original for (mod, name), original in zip(functions, before)))
        self.assertNotIn('collect', d.ACTIONS)
        self.assertNotIn('analyze', d.ACTIONS)
        self.assertNotIn('stage2', d.ACTIONS)
        self.assertFalse((d.POOL/'stage-1.json').exists())
        self.assertFalse((d.POOL/'stage-1-gate.json').exists())

    def test_receipts_refuse_wrong_method_location_tree_phase_and_eligibility(self):
        identities, evidence = {'synthetic-method': 'test-only'}, {'synthetic-raw': 'test-only'}
        with tempfile.TemporaryDirectory(prefix='incise-prefix-receipt-') as temp:
            root = Path(temp)
            artifact = root/'synthetic-artifact.json'; artifact.write_text('{"synthetic_only":true}')
            moved = root/'moved-artifact.json'; moved.write_bytes(artifact.read_bytes())
            receipt = root/'synthetic-receipt.json'
            original = dict(action='verify', method_sources=identities, stage=1, diagnostic_only=True,
                attempts=36, original_gate_eligible=False, model_payloads_changed=False,
                original_all_targets_roundtrip_assertion_passed=False, inspection_audit_amendment_sha256=d.AMENDMENT_SHA,
                original_full_verifier_passed=False, native_identity_all_verified=False, native_identity_amendment_sha256=d.NATIVE_AMENDMENT_SHA,
                original_collector_unmodified=True, scoring_rules_unchanged=True, model_generations_by_auditor=0,
                immutable_evidence_files=1, immutable_evidence_sha256=self.h.evidence_digest(evidence),
                bound_files={str(artifact.resolve()): d.sha(artifact)})
            receipt.write_text(json.dumps(original))
            d.require(receipt, 'verify', identities, [artifact], evidence, self.h)
            for method, bindings, tree, action in [({'changed': 'changed'}, [artifact], evidence, 'verify'),
                     (identities, [moved], evidence, 'verify'), (identities, [artifact], {}, 'verify'),
                     (identities, [artifact], evidence, 'packets')]:
                with self.assertRaises(AssertionError):
                    d.require(receipt, action, method, bindings, tree, self.h)
            for key, value in [('attempts', 40), ('diagnostic_only', False), ('original_gate_eligible', True),
                               ('stage', 2), ('model_generations_by_auditor', 1)]:
                changed = dict(original); changed[key] = value
                receipt.write_text(json.dumps(changed))
                with self.assertRaises(AssertionError):
                    d.require(receipt, 'verify', identities, [artifact], evidence, self.h)


if __name__ == '__main__':
    unittest.main()
