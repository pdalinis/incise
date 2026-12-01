import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sensenova_hermes_everyday_gate_v1 import await_case_review


class EverydayReviewGateTests(unittest.TestCase):
    def setup_pool(self,directory):
        pool=Path(directory);(pool/'raw.jsonl').write_text('fixed result prefix\n');return pool

    def decision(self,pool,**changes):
        value={'case_id':'sample','raw_prefix_sha256':hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest(),'continue':True};value.update(changes)
        (pool/'review-sample.json').write_text(json.dumps(value))

    def test_accept_matching_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_pool(d);self.decision(p);self.assertTrue(await_case_review(p,'sample',1))

    def test_operator_stop(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_pool(d);self.decision(p,**{'continue':False});self.assertFalse(await_case_review(p,'sample',1))

    def test_wrong_prefix_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_pool(d);self.decision(p,raw_prefix_sha256='wrong')
            with self.assertRaises(AssertionError):await_case_review(p,'sample',1)

    def test_wrong_case_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.setup_pool(d);self.decision(p,case_id='other')
            with self.assertRaises(AssertionError):await_case_review(p,'sample',1)

    def test_timeout_is_not_approval(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(await_case_review(self.setup_pool(d),'sample',0.01))


if __name__=='__main__':unittest.main()
