"""Public synthetic inspection cases using original frozen checks/oracle."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
ROOT = Path('/private/tmp/incise-lfm3-constant-catalog-system-refs-v40-20261123')
sys.path.insert(0, str(ROOT/'bench'))
import constant_catalog_original_effects_v41 as effects

spec = importlib.util.spec_from_file_location('inspection_accounting', Path(__file__).with_name('constant_catalog_prefix_inspections_v41.py'))
accounting = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accounting)
digest = lambda value: hashlib.sha256(value.encode()).hexdigest()


def fixture(source='# Handbook\n\n## Links -> notes\n\nReference.\n'):
    state = {'handbook.md': source, 'AGENTS.md': 'Keep unrelated bytes.\n'}
    instructions = dict(path='AGENTS.md', hash=digest(state['AGENTS.md']))
    targets = [dict(id='public:d', kind='document')]
    for index, entry in enumerate(effects.oracle.section_outline(source)):
        targets.append(dict(id=f'public:s{index}', kind='section', address=dict(heading=entry['path'], ordinal=entry['ordinal'])))
    detail = dict(path='handbook.md', source_hash=digest(source), source=source,
                  scope=dict(kind='document'), targets=targets, list_selectors=[],
                  instruction_scope=[instructions], instructions=[dict(**instructions, text=state['AGENTS.md'])])
    return state, detail


class InspectionTests(unittest.TestCase):
    def test_known_refusal_is_recorded_with_original_inspection_checks_and_no_changes(self):
        state, detail = fixture()
        before, original_detail = copy.deepcopy(state), copy.deepcopy(detail)
        with self.assertRaises(effects.oracle.OpError):
            effects.inspect(state, detail)
        originals = effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section
        with accounting.InspectionAccounting(effects) as audit:
            self.assertFalse(effects.inspect(state, detail))
            self.assertEqual(len(audit.defects), 1)
            self.assertEqual(audit.defects[0]['target']['id'], 'public:s1')
            self.assertFalse(audit.summary()['original_all_targets_roundtrip_assertion_passed'])
        self.assertEqual(state, before)
        self.assertEqual(detail, original_detail)
        self.assertEqual((effects.inspect, effects.verify_trace, effects.primary, effects.oracle.resolve_section), originals)

    def test_normal_canonical_targets_still_pass_original_inspection(self):
        state, detail = fixture('# Handbook\n\n## Notes\n\nReference.\n')
        with accounting.InspectionAccounting(effects) as audit:
            self.assertFalse(effects.inspect(state, detail))
            self.assertEqual(audit.defects, [])

    def test_missing_duplicate_unknown_and_wrong_ordinal_targets_refuse(self):
        for case in ('missing', 'duplicate-id', 'duplicate-address', 'unknown-heading', 'wrong-ordinal', 'wrong-kind'):
            with self.subTest(case=case):
                state, detail = fixture()
                if case == 'missing': detail['targets'].pop()
                elif case == 'duplicate-id': detail['targets'][-1]['id'] = detail['targets'][0]['id']
                elif case == 'duplicate-address': detail['targets'][-1]['address'] = copy.deepcopy(detail['targets'][1]['address'])
                elif case == 'unknown-heading': detail['targets'][-1]['address']['heading'] = 'Missing -> heading'
                elif case == 'wrong-ordinal': detail['targets'][-1]['address']['ordinal'] = 1
                else: detail['targets'][-1]['kind'] = 'unknown'
                with accounting.InspectionAccounting(effects) as audit:
                    with self.assertRaises(AssertionError): effects.inspect(state, detail)
                    self.assertEqual(audit.defects, [])

    def test_source_hash_body_instructions_and_list_selector_checks_stay_strict(self):
        for case in ('source-hash', 'body', 'instructions', 'list-selectors'):
            with self.subTest(case=case):
                state, detail = fixture()
                if case == 'source-hash': detail['source_hash'] = 'changed'
                elif case == 'body': detail['source'] += 'Injected text.'
                elif case == 'instructions': detail['instructions'][0]['text'] = 'Changed rules.'
                else: detail['list_selectors'] = [dict(injected=True)]
                with accounting.InspectionAccounting(effects) as audit:
                    with self.assertRaises(AssertionError): effects.inspect(state, detail)
                    self.assertEqual(audit.defects, [])

    def fake_effects(self, resolver):
        oracle = SimpleNamespace(find_sections=effects.oracle.find_sections, section_outline=effects.oracle.section_outline,
                                 OpError=effects.oracle.OpError, resolve_section=resolver)
        return SimpleNamespace(oracle=oracle, inspect=effects.inspect, verify_trace=effects.verify_trace, primary=effects.primary)

    def test_unrelated_resolver_refusal_and_misdirected_success_remain_fatal(self):
        state, detail = fixture()
        def unrelated(*unused): raise effects.oracle.OpError('Unrelated refusal')
        def wrong(source, address): return effects.oracle.find_sections(source)[-1]
        for resolver in (unrelated, wrong):
            with self.subTest(resolver=resolver.__name__):
                target = self.fake_effects(resolver)
                with accounting.InspectionAccounting(target) as audit:
                    with self.assertRaises(AssertionError): target.inspect(state, detail)
                    self.assertEqual(audit.defects, [])

    def test_unresolvable_section_mutation_is_never_repaired(self):
        state, detail = fixture()
        with accounting.InspectionAccounting(effects):
            with self.assertRaises(AssertionError):
                effects.primary(state['handbook.md'], detail, 'view_section_append', dict(target='public:s1', text='Forbidden repair.'))


if __name__ == '__main__':
    unittest.main()
