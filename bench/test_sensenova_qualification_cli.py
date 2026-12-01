import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
WRAPPER = ROOT / 'bench/sensenova_qualification_cli.py'


@unittest.skipUnless(BINARY.is_file(), 'Build the CLI first')
class QualificationIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='incise-qualification-')
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.allowed = self.directory/'allowed.md'
        self.outside = self.directory/'outside.md'
        for path in (self.allowed, self.outside): shutil.copyfile(ROOT/'corpus/lists/nested-mixed.md', path)
        self.original = self.outside.read_bytes()
        self.checks = self.directory/'checks.jsonl'
        self.refusals = self.directory/'refusals.jsonl'
        self.env = {**os.environ, 'SENSENOVA_REAL_INCISE': str(BINARY), 'SENSENOVA_ALLOWED_FILE': str(self.allowed),
                    'SENSENOVA_CHECK_TRACE': str(self.checks), 'SENSENOVA_ISOLATION_TRACE': str(self.refusals)}
        inspected = subprocess.run([str(BINARY), 'lists', str(self.allowed), '--json'], capture_output=True, check=True)
        self.assertIn('Loose vs tight', json.loads(inspected.stdout)['text'])
        self.arguments = {'list': {'heading':'Nested and mixed lists > Loose vs tight','ordinal':1},
                          'text':'fixture isolation probe','position':'end'}

    def run_mutation(self, path):
        digest = hashlib.sha256(self.allowed.read_bytes()).hexdigest()
        return subprocess.run([sys.executable,str(WRAPPER),'list-add-item',str(path),'--args',json.dumps(self.arguments),
                               '--if-match',digest,'--json'],env=self.env,capture_output=True)

    def test_outside_mutation_is_refused_before_any_file_change(self):
        result = self.run_mutation(self.outside)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(json.loads(result.stdout)['ok'])
        self.assertEqual(self.outside.read_bytes(),self.original)
        self.assertEqual(self.allowed.read_bytes(),self.original)
        self.assertFalse(self.checks.exists())
        refusal=json.loads(self.refusals.read_text())
        self.assertEqual(refusal['target'],str(self.outside.resolve()))

    def test_canonical_alias_runs_the_real_guarded_edit_and_checker(self):
        (self.directory/'alias').mkdir()
        result=self.run_mutation(self.directory/'alias'/'..'/'allowed.md')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(json.loads(result.stdout)['changed'])
        self.assertIn(b'fixture isolation probe',self.allowed.read_bytes())
        self.assertEqual(self.outside.read_bytes(),self.original)
        self.assertFalse(self.refusals.exists())
        self.assertEqual(json.loads(self.checks.read_text())['report']['status'],'clean')
        checked=subprocess.run([str(BINARY),'check',str(self.allowed),'--json'],capture_output=True,check=True)
        self.assertEqual(json.loads(checked.stdout)['status'],'clean')


if __name__=='__main__':unittest.main()
