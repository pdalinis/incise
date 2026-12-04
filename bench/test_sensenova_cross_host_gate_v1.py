import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from sensenova_cross_host_gate_v1 import latency,review_errors


class GateTests(unittest.TestCase):
    def test_authored_slow_turns_cannot_be_dropped_from_latency(self):
        rows=[{'elapsed_s':10} for _ in range(48)]+[{'elapsed_s':300} for _ in range(8)]
        self.assertFalse(latency(rows)['pass'])
        self.assertEqual(latency(rows)['p95_s'],300)
        self.assertFalse(latency(rows[:48])['pass'])
        self.assertTrue(latency([{'elapsed_s':90} for _ in range(56)])['pass'])

    def test_review_cannot_be_reused_after_a_record_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            pool=Path(tmp);plan={'cases':[{'id':'case','turns':[{}]}]}
            raw=b'{"case_id":"case","turn":1,"final_content":"actual"}\n'
            review={'case_id':'case','continue':True,'raw_prefix_sha256':hashlib.sha256(raw).hexdigest(),'review':'Reviewed the real current-turn facts.'}
            (pool/'review-case.json').write_text(json.dumps(review))
            self.assertEqual(review_errors(pool,plan,raw),[])
            self.assertTrue(review_errors(pool,plan,raw.replace(b'actual',b'changed')))


if __name__=='__main__':unittest.main()
