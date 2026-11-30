"""Verifier-only accounting for independently proven unusable section IDs.

Every mutation still uses the frozen resolver/oracle. A successful resolution
to the wrong section or any unknown refusal remains fatal. No capture changes.
"""
import copy


class InspectionAccounting:
    def __init__(self, effects):
        self.effects = effects
        self.oracle = effects.oracle
        self.original_inspect = effects.inspect
        self.original_verify = effects.verify_trace
        self.original_primary = effects.primary
        self.original_resolver = effects.oracle.resolve_section
        self.defects = []
        self.traces = []

    def __enter__(self):
        self.effects.inspect = self.inspect
        self.effects.verify_trace = self.verify_trace
        return self

    def __exit__(self, *exception):
        self.effects.inspect = self.original_inspect
        self.effects.verify_trace = self.original_verify
        assert self.effects.primary is self.original_primary
        assert self.oracle.resolve_section is self.original_resolver

    def inspect(self, state, detail):
        if detail['scope']['kind'] == 'new-document':
            return self.original_inspect(state, detail)
        source = state[detail['path']]
        sections = self.oracle.find_sections(source)
        outline = self.oracle.section_outline(source)
        assert len(sections) == len(outline)
        targets = detail['targets']
        assert all(isinstance(target['id'], str) and target['id'] for target in targets)
        assert all(target['kind'] in ('document', 'section', 'table', 'list', 'frontmatter', 'new-document') for target in targets)
        assert len({target['id'] for target in targets}) == len(targets), 'Duplicate issued target ID.'
        offered = [target for target in targets if target['kind'] == 'section']
        keys = []
        for target in offered:
            address = target['address']
            assert isinstance(address['heading'], str) and type(address['ordinal']) is int and address['ordinal'] >= 0
            keys.append((address['heading'], address['ordinal']))
        assert len(set(keys)) == len(keys), 'Duplicate canonical section descriptor.'
        if detail['scope']['kind'] == 'document':
            assert set(keys) == {(entry['path'], entry['ordinal']) for entry in outline}, 'Incomplete or forged section catalog.'
        unusable = set()
        found = []
        for target in offered:
            address = target['address']
            matches = [index for index, entry in enumerate(outline)
                       if (entry['path'], entry['ordinal']) == (address['heading'], address['ordinal'])]
            assert len(matches) == 1, 'Target is not an independently emitted canonical section.'
            expected = sections[matches[0]]
            try:
                resolved = self.original_resolver(source, dict(path=address['heading'], ordinal=address['ordinal']))
            except self.oracle.OpError as error:
                assert str(error).startswith('no section at path "'), 'Unrelated section refusal is not accounted.'
                assert any('>' in component for component in expected.path), 'No literal separator in the actual heading.'
                unusable.add(target['id'])
                found.append(dict(path=detail['path'], source_hash=detail['source_hash'], target=copy.deepcopy(target),
                    refusal=str(error), defect='unusable-published-section-address',
                    independently_scanned_heading_components=list(expected.path), original_target_resolves=False))
            else:
                assert resolved == expected, 'A published target resolves to the wrong section.'
        projected = copy.deepcopy(detail)
        projected['targets'] = [target for target in projected['targets'] if target['id'] not in unusable]
        # Run all original source, hash, instructions, table/list and selector
        # checks. Only the independently accounted unusable descriptors are
        # excluded from the old all-section-addresses-resolve assertion.
        result = self.original_inspect(state, projected)
        self.defects.extend(found)
        return result

    def verify_trace(self, work, row):
        before = len(self.defects)
        original = self.original_verify(work, row)
        defects = copy.deepcopy(self.defects[before:])
        result = dict(original, inspection_address_defects=defects,
                      original_all_targets_roundtrip_assertion_passed=not defects)
        self.traces.append(dict(task_id=row['task_id'], condition=row['condition'],
                               defects=defects, original_all_targets_roundtrip_assertion_passed=not defects))
        return result

    def summary(self):
        return dict(diagnostic_only=True, original_gate_eligible=False,
                    original_all_targets_roundtrip_assertion_passed=not self.defects,
                    unusable_target_observations=len(self.defects), traces=copy.deepcopy(self.traces),
                    mutation_oracle_and_resolver_unchanged=True,
                    limitation='Known unusable published addresses are defects, not usable targets. Original mutation replay remains strict; no model call or capture is repaired.')
