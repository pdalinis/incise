"""Receipt-path regression and refusal probes using the retained actual model row."""
import copy
import json
from pathlib import Path
import unittest

import mellum_hermes_normal_audit_v3 as old
import mellum_hermes_normal_audit_v4 as current

ROOT = Path(__file__).resolve().parents[1]


class ReceiptPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT / 'bench/mellum_hermes_normal_v9_full_20261204_plan.json').read_text())
        cls.row = json.loads((ROOT / plan['results']['live'] / 'raw.jsonl').read_text().splitlines()[0])
        cls.case = next(c for c in plan['cases'] if c['id'] == cls.row['case_id'])
        cls.step = cls.case['turns'][0]

    def outcome(self, row):
        review = {'row_sha256': current.row_digest(row),
                  'reply_sha256': current.digest(row['final_content']),
                  'factual_pass': True, 'evidence': 'Counterfactual receipt probe only.'}
        return current.audit_row(row, self.case, self.step, review)

    def altered(self, mutate, failure):
        row = copy.deepcopy(self.row)
        mutate(row)
        out = self.outcome(row)
        self.assertFalse(out['pass'])
        self.assertIn(failure, out['failures'])

    def test_actual_relative_path_row_passes_without_modification(self):
        self.assertTrue(self.outcome(self.row)['pass'])
        out = old.audit_row(self.row, self.case, self.step)
        self.assertIn('missing_structured_final_hash_write', out['failures'])
        self.assertIn('missing_actual_child_final_check', out['failures'])

    def test_only_matching_project_path_spellings_are_equivalent(self):
        project = Path(self.row['work']) / 'project'
        expected = self.row['checks']['atlas.md']
        for path in ('atlas.md', './atlas.md', str(project / 'atlas.md')):
            with self.subTest(path=path):
                actual = {**expected, 'path': path}
                self.assertTrue(current.check_matches(actual, expected, project, 'atlas.md'))
        for path in ('', None, 1, 'other/atlas.md', '../atlas.md', '/tmp/atlas.md'):
            with self.subTest(path=path):
                self.assertFalse(current.check_matches({**expected, 'path': path}, expected, project, 'atlas.md'))

    def test_report_contents_must_match_exactly(self):
        project = Path(self.row['work']) / 'project'
        expected = self.row['checks']['atlas.md']
        for change in ({'hash': '0' * 64}, {'status': 'clean'}, {'findings': []},
                       {'schema_version': 2}, {'changed': True}, {'extra': True}):
            with self.subTest(change=change):
                self.assertFalse(current.check_matches({**expected, **change}, expected, project, 'atlas.md'))

    def test_wrong_cli_target_cannot_borrow_matching_report(self):
        def mutate(row):
            for record in row['incise_cli']:
                if record.get('check'):
                    record['argv'][1] = 'other.md'
        self.altered(mutate, 'missing_structured_final_hash_write')

    def test_wrong_write_report_path_is_refused(self):
        def mutate(row):
            for record in row['incise_cli']:
                if record.get('check'):
                    record['check']['path'] = '../atlas.md'
        self.altered(mutate, 'missing_structured_final_hash_write')

    def test_wrong_child_report_path_is_refused(self):
        def mutate(row):
            for result in row['tool_results']:
                for packet in current.packets(result.get('details', {})):
                    if packet.get('source') == 'incise-check':
                        packet['report']['path'] = 'other.md'
        self.altered(mutate, 'missing_actual_child_final_check')

    def test_parent_check_alone_cannot_pass(self):
        self.altered(lambda r: [t.update(details={}) for t in r['tool_results']],
                     'missing_actual_child_final_check')

    def test_no_structured_write_cannot_pass(self):
        self.altered(lambda r: r.update(incise_cli=[]), 'missing_structured_final_hash_write')

    def test_mismatched_inspection_still_refused(self):
        self.altered(lambda r: [w['inspection'].update(hash='0' * 64)
                               for w in r['incise_cli'] if w.get('inspection')],
                     'mutation_inspection_mismatch')

    def test_incorrect_requested_document_still_refused(self):
        self.altered(lambda r: r['documents'].update({'atlas.md': r['initial_documents']['atlas.md']}),
                     'requested_final_documents_incorrect')


if __name__ == '__main__':
    unittest.main()
