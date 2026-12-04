"""Fault probes for supplemental scoring; records here are deliberately synthetic."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from mellum_kb_contract_audit_v1 import ROOT, audit


class ContractAuditTests(unittest.TestCase):
    def score(self, document, generic=False, structured=True):
        with tempfile.TemporaryDirectory(prefix='contract-audit-test-', dir=ROOT / 'target') as directory:
            work = Path(directory)
            digest = hashlib.sha256(document.encode()).hexdigest()
            binary = work / 'fake-binary'
            binary.write_bytes(b'synthetic-scoring-probe')
            case = {'id': 'typed', 'expected_operations': [{'operation': 'frontmatter-set-typed',
                    'arguments': {'key': 'draft', 'value': 'true'}}]}
            (work / 'cases.json').write_text(json.dumps({'cases': [case]}))
            trace = work / 'trace.jsonl'
            trace.write_text(json.dumps({'exit': 0, 'argv': ['frontmatter-set-typed', 'note.md'],
                                         'check': {'hash': digest}}) + '\n' if structured else '')
            row = {'task_id': 'typed', 'seed': 0, 'initial_sha256': 'different', 'final_sha256': digest,
                   'final_document': document, 'cli_trace': str(trace.relative_to(ROOT)),
                   'tool_results': [{'name': 'edit', 'is_error': False, 'details': {'changed': True}}] if generic else []}
            (work / 'raw.jsonl').write_text(json.dumps(row) + '\n')
            plan = {'source_sha256': {}, 'binary': str(binary), 'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                    'cases': str(work / 'cases.json'), 'results_dir': str(work), 'tasks': ['typed'], 'seeds': [0]}
            path = work / 'plan.json'
            path.write_text(json.dumps(plan))
            return audit(path)

    def test_correct_typed_structured_record(self):
        self.assertTrue(self.score('---\ndraft: "true"\n---\n')['contract_gate'])

    def test_boolean_cannot_pass_as_requested_string(self):
        result = self.score('---\ndraft: true\n---\n')
        self.assertFalse(result['contract_gate'])
        self.assertEqual(result['scalar_intent_pass'], 0)
        self.assertEqual(result['structured_dispatch_pass'], 1)

    def test_correct_bytes_do_not_hide_a_generic_mutation(self):
        result = self.score('---\ndraft: "true"\n---\n', generic=True)
        self.assertFalse(result['contract_gate'])
        self.assertEqual(result['scalar_intent_pass'], 1)
        self.assertEqual(result['structured_dispatch_pass'], 0)

    def test_missing_actual_structured_trace_is_unproven(self):
        self.assertFalse(self.score('---\ndraft: "true"\n---\n', structured=False)['contract_gate'])

    def test_missing_or_unparseable_metadata_fails_closed(self):
        for doc in ('---\nother: true\n---\n', '---\ndraft: [\n---\n', '# No metadata\n'):
            with self.subTest(doc=doc):
                self.assertFalse(self.score(doc)['contract_gate'])


if __name__ == '__main__':
    unittest.main()
