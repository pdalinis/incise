"""Review ordering, hidden labels, byte evidence, and immutable factual seals."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import wiki_campaign as shared
import wiki_review_v2 as review


class WikiReviewV2Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='incise-wiki-review-test-')
        self.work = Path(self.temporary.name).resolve()
        (self.work / 'snapshot').mkdir()
        (self.work / 'snapshot/note.md').write_bytes(b'# Doc\r\n')
        self.stage = self.work / 'live/2305'
        self.stage.mkdir(parents=True)
        shared.new_json(self.work / 'progress.json', {'phase': 'awaiting_blinded_review', 'seed': 2305})
        shared.new_json(self.work / 'campaign-manifest.json', {'conditions': {'plain': {}, 'eof': {}}, 'intake_commitment': {'test': 'sealed'}})
        shared.new_json(self.stage / 'parser-replay.json', {'records': [{'same_calls_as_delivered': True}], 'partial_sessions': []})
        self.tasks, self.rows = [], []
        for i in range(20):
            task = {'id': f'pilot-{i + 1:03d}', 'prompt': 'Read the document.', 'category': 'read',
                    'rubric': {'reference': 'Answer.'}, 'inputs': ['note.md'], 'expected_files': {}}
            self.tasks.append(task)
            for condition in ['plain', 'eof']:
                trace = self.stage / 'traces' / task['id'] / condition
                shutil.copytree(self.work / 'snapshot', trace / 'final-wiki')
                files = shared.intake.tree_hashes(trace / 'final-wiki')
                shared.new_json(trace / 'result.json', {'final_files': files, 'final_content': 'Answer.', 'timed_out': False, 'capped': False,
                    'turns': [{'finish_reason': 'stop'}], 'tool_calls': [{'function': {'name': 'read', 'arguments': '{"path":"note.md"}'}}],
                    'tool_results': [{'name': 'read', 'is_error': False, 'content': '# Doc\r\n', 'details': {'elapsed_s': 9001}}]})
                self.rows.append({'task_id': task['id'], 'condition': condition, 'trace_dir': str(trace), 'files': files, 'elapsed_s': 9001})
        self.write_rows()

    def tearDown(self):
        self.temporary.cleanup()

    def write_rows(self):
        (self.stage / 'sessions.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in self.rows))

    def prepare(self):
        with patch.object(review.intake, 'load_prepared', return_value=({}, {'tasks': self.tasks})):
            with patch.object(review.intake, 'commitment', return_value={'test': 'sealed'}):
                return review.prepare(self.work, 2305, 'review-v1')

    def facts(self, directory):
        data = shared.load(directory / 'facts-template.json')
        for row in data['judgments']:
            row.update(answer_correct=True, changes_correct=True, harmful=False, reason='Explicit fixture judgment for review-pipeline testing.')
        path = self.work / 'facts.json';shared.new_json(path, data)
        return path

    def policies(self, directory):
        data = shared.load(directory / 'policy-template.json')
        for row in data['judgments']:
            row.update(policy_correct=True, reason='Explicit fixture policy judgment.')
        path = self.work / 'policies.json';shared.new_json(path, data)
        return path

    def test_live_or_incomplete_stages_cannot_expose_review_packets(self):
        path = self.work / 'progress.json'
        path.write_text(json.dumps({'phase': 'live', 'seed': 2305}))
        with self.assertRaisesRegex(RuntimeError, 'no live-stage review'):
            self.prepare()
        path.write_text(json.dumps({'phase': 'awaiting_blinded_review', 'seed': 2305}))
        self.rows.pop();self.write_rows()
        with self.assertRaisesRegex(RuntimeError, 'full frozen forty-session'):
            self.prepare()
        self.assertFalse((self.work / 'reviews').exists())

    def test_factual_packets_hide_condition_timing_and_tools_and_preserve_crlf(self):
        directory = self.prepare()
        self.assertEqual(len(list(directory.glob('facts-*.json'))), 41)
        for path in directory.glob('facts-*.json'):
            if path.name == 'facts-template.json':continue
            data = shared.load(path)
            self.assertEqual(data['reference_documents']['note.md'], '# Doc\r\n')
            for forbidden in ['condition', 'elapsed_s', 'tool_calls', '9001']:
                self.assertNotIn(forbidden + '"', json.dumps(data))
        self.assertFalse(list(directory.glob('policy-*.json')))

    def test_policy_requires_a_sealed_factual_review_and_export_cannot_overwrite(self):
        directory = self.prepare()
        with self.assertRaises(FileNotFoundError):
            review.seal_policy(directory, self.work / 'missing.json')
        review.seal_facts(directory, self.facts(directory))
        policy = self.policies(directory)
        review.seal_policy(directory, policy)
        result = shared.load(self.stage / 'review.json')
        self.assertEqual(len(result['judgments']), 40)
        self.assertEqual({(r['task_id'], r['condition']) for r in result['judgments']}, {(r['task_id'], r['condition']) for r in self.rows})
        with self.assertRaises(FileExistsError):
            review.seal_policy(directory, policy)

    def test_policy_repeats_exact_original_read_task_and_rubric_without_labels(self):
        directory = self.prepare()
        review.seal_facts(directory, self.facts(directory))
        for row in shared.load(directory / 'policy-template.json')['judgments']:
            path = directory / f"policy-{row['review_id']}.json"
            packet = shared.load(path)
            factual = shared.load(directory / path.name.replace('policy-', 'facts-'))
            self.assertEqual({key: packet[key] for key in ('prompt', 'category', 'rubric')},
                             {key: factual[key] for key in ('prompt', 'category', 'rubric')})
            self.assertEqual(packet['category'], 'read')
            self.assertIn('read-only question needs no edit, date or stamp', packet['instruction'])
            self.assertNotIn('condition', packet)
            self.assertNotIn('elapsed_s', packet)
            self.assertEqual(packet['tool_calls'][0]['function']['name'], 'read')
            self.assertEqual(packet['tool_results'], [{'name': 'read', 'is_error': False, 'content': '# Doc\r\n'}])

    def test_aborted_answers_cannot_be_marked_correct_even_with_exact_files(self):
        path = Path(self.rows[0]['trace_dir']) / 'result.json'
        result = shared.load(path);result['timed_out'] = True;result['turns'][-1]['finish_reason'] = 'aborted'
        path.write_text(json.dumps(result))
        directory = self.prepare()
        with self.assertRaisesRegex(RuntimeError, 'cannot be marked correct'):
            review.seal_facts(directory, self.facts(directory))
        self.assertFalse((directory / 'facts-sealed.json').exists())

    def test_sealed_facts_cannot_change_after_policy_exposure(self):
        directory = self.prepare()
        review.seal_facts(directory, self.facts(directory))
        path = directory / 'facts-sealed.json'
        data = shared.load(path);next(iter(data['judgments'].values()))['answer_correct'] = False
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(RuntimeError, 'changed after policy exposure'):
            review.seal_policy(directory, self.policies(directory))
        self.assertFalse((self.stage / 'review.json').exists())

    def test_a_positive_review_cannot_approve_an_unauthorized_file_change(self):
        row = self.rows[0];trace = Path(row['trace_dir'])
        (trace / 'final-wiki/extra.md').write_bytes(b'# Extra\n')
        row['files'] = shared.intake.tree_hashes(trace / 'final-wiki')
        result = shared.load(trace / 'result.json');result['final_files'] = row['files']
        (trace / 'result.json').write_text(json.dumps(result));self.write_rows()
        directory = self.prepare()
        with self.assertRaisesRegex(RuntimeError, 'unauthorized changes cannot be marked correct'):
            review.seal_facts(directory, self.facts(directory))
        self.assertFalse((directory / 'facts-sealed.json').exists())

    def test_unknown_ids_inferred_booleans_and_blank_reasons_refuse(self):
        for rows in [[{'review_id': 'unknown', 'answer_correct': True, 'reason': 'Explicit'}],
                     [{'review_id': 'known', 'answer_correct': 1, 'reason': 'Explicit'}],
                     [{'review_id': 'known', 'answer_correct': True, 'reason': ''}]]:
            path = self.work / 'bad.json';path.write_text(json.dumps({'judgments': rows}))
            with self.assertRaises(RuntimeError):
                review.judgments(path, ['known'], ('answer_correct',))


if __name__ == '__main__':
    unittest.main()
