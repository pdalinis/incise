import copy
import json
from pathlib import Path
import unittest
from sensenova_check_review import review_checks
ROOT=Path(__file__).resolve().parents[1]
class PreservedInformationalFindings(unittest.TestCase):
    def test_real_preserved_findings_are_allowed_but_new_or_automatic_findings_are_not(self):
        pool=ROOT/'bench/results/sensenova_loop_9b_q8_native_qualification_s23_v1_20261130'
        rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
        checks=json.loads((pool/'post_mutation_checks.json').read_text())
        plan={'binary':str(ROOT/'target/debug/incise')}
        report=review_checks(plan,rows,checks)
        self.assertTrue(report['accepted']);self.assertEqual(report['clean'],41)
        self.assertEqual(len(report['preserved_informational_reports']),2)
        original=next(c for c in checks if c['report']['status']=='info')
        moved=copy.deepcopy(original);moved['report']['findings'][0]['span']['start']+=10
        self.assertTrue(review_checks(plan,rows,[moved])['accepted'])
        for field,value in [('code','table.new_regression'),('repair_class','automatic'),('severity','error')]:
            changed=copy.deepcopy(original);changed['report']['findings'][0][field]=value
            with self.subTest(field=field):self.assertFalse(review_checks(plan,rows,[changed])['accepted'])
        mutated=copy.deepcopy(original);mutated['report']['written']=True
        self.assertFalse(review_checks(plan,rows,[mutated])['accepted'])
if __name__=='__main__':unittest.main()
