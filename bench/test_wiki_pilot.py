import copy
import json
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wiki_pilot as p
import wiki_route_reach as reach

class PilotIntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='incise-pilot-intake-test-')
        self.root=Path(self.tmp.name);self.source=self.root/'source';self.source.mkdir()
        self.raw=b'Original paragraph with \\| and CRLF.\r\nAnother paragraph without final newline.'
        (self.source/'note.md').write_bytes(self.raw)
        (self.source/'other.md').write_bytes(b'Other paragraph.\n')
        self.task={'id':'pilot-001','category':'read','provenance':'authored-from-real-documents','prompt':'What does the note say?',
            'inputs':['note.md'],'expected_files':{},'rubric':{'reference':'PRIVATE_REFERENCE_NOT_FOR_MODEL','requirements':['Answer the actual question.']},'reviewed':True}
        self.pack={'schema_version':1,'files':['note.md','other.md'],'tasks':[self.task]}
        self.pack_path=self.root/'private-tasks.json';self.work=self.root/'private-work'
    def tearDown(self):self.tmp.cleanup()
    def prepare(self,pack=None):
        self.pack_path.write_text(json.dumps(pack or self.pack));return p.prepare(self.source,self.pack_path,self.work)
    def test_snapshot_preserves_bytes_source_and_private_modes(self):
        result=self.prepare()
        self.assertEqual(result['status'],'prepared')
        self.assertEqual((self.work/'snapshot/note.md').read_bytes(),self.raw)
        self.assertEqual((self.source/'note.md').read_bytes(),self.raw)
        self.assertEqual(stat.S_IMODE(self.work.stat().st_mode),0o700)
        self.assertEqual(stat.S_IMODE((self.work/'tasks.json').stat().st_mode),0o600)
        self.assertFalse(p.readiness(self.work)['twenty_reviewed_tasks'])
    def test_paired_trials_are_identical_and_oracles_are_not_model_inputs(self):
        self.prepare();a=p.make_trial(self.work,'pilot-001','standard');b=p.make_trial(self.work,'pilot-001','lfm3-routed')
        self.assertEqual(p.tree_hashes(a/'wiki'),p.tree_hashes(b/'wiki'))
        for trial in (a,b):
            text=(trial/'model-input.json').read_text()
            self.assertNotIn('PRIVATE_REFERENCE',text);self.assertNotIn('expected_files',text)
            self.assertEqual(sorted(p.tree_hashes(trial/'wiki')),['note.md','other.md'])
        with self.assertRaises(p.PilotError):p.make_trial(self.work,'pilot-001','standard')
    def test_read_changes_fail_preservation_and_never_auto_pass_prose(self):
        self.prepare();trial=p.make_trial(self.work,'pilot-001','standard')
        clean=p.review_evidence(self.work,'pilot-001','standard')
        self.assertTrue(clean['golden_match']);self.assertEqual(clean['task_correctness'],'needs_blinded_review')
        (trial/'wiki/other.md').write_bytes(b'Changed paragraph.')
        evidence=p.review_evidence(self.work,'pilot-001','standard')
        self.assertFalse(evidence['mechanical_preservation_passed']);self.assertFalse(evidence['golden_match'])
        self.assertEqual(evidence['unexpected_changes'],['other.md'])
        self.assertEqual((self.source/'other.md').read_bytes(),b'Other paragraph.\n')
    def test_exact_edit_still_requires_answer_review_and_protects_other_files(self):
        changed=b'Requested paragraph change.\r\n'
        pack=copy.deepcopy(self.pack);pack['tasks'][0].update(category='edit',expected_files={'note.md':p.digest(changed)})
        self.prepare(pack);trial=p.make_trial(self.work,'pilot-001','lfm3-routed')
        (trial/'wiki/note.md').write_bytes(changed)
        evidence=p.review_evidence(self.work,'pilot-001','lfm3-routed')
        self.assertTrue(evidence['golden_match']);self.assertTrue(evidence['mechanical_preservation_passed'])
        self.assertEqual(evidence['task_correctness'],'needs_blinded_review')
        self.assertEqual((self.source/'note.md').read_bytes(),self.raw)
        (trial/'wiki/note.md').write_bytes(b'An incorrect whole-file replacement.')
        bad=p.review_evidence(self.work,'pilot-001','lfm3-routed')
        self.assertTrue(bad['file_scope_passed']);self.assertFalse(bad['mechanical_preservation_passed'])
    def test_source_snapshot_and_manifest_changes_are_detected(self):
        self.prepare();(self.source/'note.md').write_bytes(b'External concurrent change.')
        with self.assertRaisesRegex(p.PilotError,'source changed'):p.verify_source(self.work)
        (self.source/'note.md').write_bytes(self.raw)
        (self.work/'snapshot/answers.md').write_bytes(b'An accidental oracle leak.')
        with self.assertRaisesRegex(p.PilotError,'extra files'):p.load_prepared(self.work)
        (self.work/'snapshot/answers.md').unlink()
        manifest=json.loads((self.work/'snapshot-manifest.json').read_text());manifest['source_root']=str(self.work/'snapshot')
        (self.work/'snapshot-manifest.json').write_text(json.dumps(manifest))
        with self.assertRaisesRegex(p.PilotError,'sealed source manifest'):p.load_prepared(self.work)
    def test_unsafe_paths_symlinks_and_in_repo_outputs_are_refused(self):
        for value in ('../note.md','/note.md','.git/note.md','a//note.md','a/../note.md','a\\note.md','note.txt'):
            with self.assertRaises(p.PilotError):p.relative_path(value)
        (self.source/'link.md').symlink_to(self.source/'note.md')
        with self.assertRaises(p.PilotError):p.regular_file(self.source,'link.md')
        self.pack_path.write_text(json.dumps(self.pack))
        with patch.object(p,'ROOT',self.root/'repo'):
            with self.assertRaises(p.PilotError):p.prepare(self.source,self.pack_path,self.root/'repo/private')
        with self.assertRaises(p.PilotError):p.prepare(self.source,self.pack_path,self.source/'copy')
    def test_public_commitment_has_no_private_names_prompts_references_or_paths(self):
        self.prepare();value=p.commitment(self.work);text=json.dumps(value)
        for private in (str(self.source),'note.md','other.md',self.task['prompt'],'PRIVATE_REFERENCE'):self.assertNotIn(private,text)
        self.assertEqual(value['provenance']['authored-from-real-documents'],1)
        self.assertFalse(value['performs_model_inference'])
    def test_intake_requires_real_provenance_review_and_copy_relative_prompts(self):
        for change in ({'provenance':'realistic'},{'reviewed':False},{'prompt':str(self.source)+'/note.md'},
                       {'category':'read','expected_files':{'note.md':'0'*64}},{'rubric':{'reference':'','requirements':[]}}):
            pack=copy.deepcopy(self.pack);pack['tasks'][0].update(change)
            with self.assertRaises(p.PilotError):p.validate_tasks(pack,self.source)
        pack=copy.deepcopy(self.pack);pack['tasks']*=2
        with self.assertRaises(p.PilotError):p.validate_tasks(pack,self.source)
    def test_task_pack_inside_repository_is_refused(self):
        repo=self.root/'repo';repo.mkdir();pack=repo/'private-tasks.json';pack.write_text(json.dumps(self.pack))
        with patch.object(p,'ROOT',repo):
            with self.assertRaisesRegex(p.PilotError,'task packs must stay outside'):p.prepare(self.source,pack,self.work)
    def test_cpu_reach_refuses_unsafe_output_ids_before_starting_a_worker(self):
        args=SimpleNamespace(snapshot=self.source,work=self.work,tasks=self.pack_path,read_document='note.md')
        for identifier in ('../escape','/absolute','pilot-001/nested',''):
            pack=copy.deepcopy(self.pack);pack['tasks'][0]['id']=identifier
            self.pack_path.write_text(json.dumps(pack))
            with patch.object(reach.subprocess,'run') as worker:
                with self.assertRaisesRegex(p.PilotError,'uniquely identified'):reach.probe(args)
                worker.assert_not_called()
            self.assertFalse(self.work.exists())
    def test_cpu_reach_refuses_outputs_in_snapshot_and_missing_common_read(self):
        self.pack_path.write_text(json.dumps(self.pack))
        args=SimpleNamespace(snapshot=self.source,work=self.source/'output',tasks=self.pack_path,read_document='note.md')
        with self.assertRaisesRegex(p.PilotError,'outside'):reach.probe(args)
        args.work=self.work;args.read_document='missing.md'
        with patch.object(reach.subprocess,'run') as worker:
            with self.assertRaisesRegex(p.PilotError,'common read'):reach.probe(args)
            worker.assert_not_called()
        self.assertFalse(self.work.exists())

if __name__=='__main__':unittest.main()
