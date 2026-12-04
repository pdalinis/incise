"""Synthetic admission-boundary tests; mocked summaries are never model evidence."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mellum_host_regression_gate_v7 as gate


class JointGate(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.pi_plan = self.root/'pi-plan.json'
        self.hermes_plan = self.root/'hermes-plan.json'
        auditor = 'bench/mellum_hermes_normal_audit_v8.py'
        digest = hashlib.sha256((Path(gate.__file__).parent/'mellum_hermes_normal_audit_v8.py').read_bytes()).hexdigest()
        self.pi_plan.write_text(json.dumps({'tasks':[str(i) for i in range(28)], 'seeds':[0,1], 'results_dir':'pi'}))
        self.hermes_plan.write_text(json.dumps({'auditor':auditor, 'source_sha256':{auditor:digest},
            'cases':[{'id':str(i),'seed':i%2,'turns':[{}]*(2 if i<8 else 1)} for i in range(64)],
            'results':{'live':'hermes'}}))
        self.pi = {'regraded_trials':56,'pass':56,'candidate_gate':True,'incorrect_changed':[],
            'pending_reply_reviews':0,'families':{'table':{'n':54,'pass':54},'policy':{'n':2,'pass':2}},
            'seeds':{0:{'n':28,'pass':28},1:{'n':28,'pass':28}},
            'cases':[{'family':'table' if i<54 else 'policy','pass':True} for i in range(56)]}
        self.contract = {'n':56,'contract_gate':True,'cases':[{'scalar_intent_pass':True} for _ in range(56)]}
        self.hermes = {'n':72,'pass':72,'candidate_gate':True,
            'families':{'table':{'n':70,'pass':70},'policy':{'n':2,'pass':2}},
            'seeds':{'0':{'n':36,'pass':36},'1':{'n':36,'pass':36}},
            'cases':[{'family':'table' if i<70 else 'policy','pass':True,
                      'incorrect_changed':False,'unexpected_changes':[]} for i in range(72)]}
        (self.root/'pi').mkdir();(self.root/'hermes').mkdir()
        self.store()

    def store(self):
        for folder in ['pi','hermes']:
            (self.root/folder/'manual-reply-reviews.json').write_text('[]\n')
        for path,value in [('pi/workflow-verification.json',self.pi),
                           ('pi/verification.json',{'candidate_gate':True,'contract_gate':True}),
                           ('pi/contract-verification.json',self.contract),
                           ('hermes/verification.json',self.hermes)]:
            (self.root/path).write_text(json.dumps(value))

    def build(self):
        with patch.object(gate,'ROOT',self.root), patch.object(gate,'pi_audit',return_value=self.pi), \
                patch.object(gate,'contract_audit',return_value=self.contract), \
                patch.object(gate,'hermes_audit',return_value=self.hermes) as hermes:
            result = gate.build(self.pi_plan,self.hermes_plan)
            hermes.assert_called_once_with(self.hermes_plan,'live',self.root/'hermes/manual-reply-reviews.json')
            return result

    def test_declared_v8_and_json_round_trip_seed_keys_pass(self):
        result=self.build()
        self.assertTrue(result['candidate_gate'])
        self.assertEqual(result['pi']['n'],56)
        self.assertEqual(result['hermes']['n'],72)
        self.assertIn('not a release qualification',result['scope'])
        self.assertEqual(gate.hermes_audit.__module__,'mellum_hermes_normal_audit_v8')

    def test_wrong_declared_auditor_or_source_hash_refuses(self):
        initial=json.loads(self.hermes_plan.read_text())
        for field in ['auditor','hash']:
            document=copy.deepcopy(initial)
            if field=='auditor':document['auditor']='bench/mellum_hermes_normal_audit_v5.py'
            else:document['source_sha256']['bench/mellum_hermes_normal_audit_v8.py']='0'*64
            self.hermes_plan.write_text(json.dumps(document))
            with self.subTest(field=field),self.assertRaises(AssertionError):self.build()

    def test_partial_full_plan_or_wrong_seeds_refuses(self):
        initial=json.loads(self.pi_plan.read_text())
        for field,value in [('tasks',['focused']),('seeds',[2,3])]:
            self.pi_plan.write_text(json.dumps({**initial,field:value}))
            with self.subTest(field=field),self.assertRaises(AssertionError):self.build()

    def test_any_failed_component_gate_refuses(self):
        for component,field in [(self.pi,'candidate_gate'),(self.hermes,'candidate_gate'),(self.contract,'contract_gate')]:
            component[field]=False
            with self.assertRaises(AssertionError):self.build()
            component[field]=True

    def test_incorrect_documents_pending_reviews_or_failed_policy_refuse(self):
        for field,value in [('incorrect_changed',[['task',0]]),('pending_reply_reviews',1)]:
            initial=self.pi[field];self.pi[field]=value
            with self.assertRaises(AssertionError):self.build()
            self.pi[field]=initial
        self.pi['cases'][-1]['pass']=False
        with self.assertRaises(AssertionError):self.build()
        self.pi['cases'][-1]['pass']=True
        for field,value in [('incorrect_changed',True),('unexpected_changes',['other.md'])]:
            initial=self.hermes['cases'][0][field];self.hermes['cases'][0][field]=value
            with self.assertRaises(AssertionError):self.build()
            self.hermes['cases'][0][field]=initial

    def test_family_or_seed_below_floor_refuses_despite_mocked_true_flag(self):
        for component,group,key in [(self.pi,'families','table'),(self.pi,'seeds',0),
                                    (self.hermes,'families','table'),(self.hermes,'seeds','1')]:
            counts=component[group][key];initial=counts['pass'];counts['pass']=0
            with self.assertRaises(AssertionError):self.build()
            counts['pass']=initial

    def test_stored_score_or_case_drift_refuses(self):
        for path,field,value in [('pi/workflow-verification.json','pass',55),
                                 ('pi/contract-verification.json','contract_gate',False),
                                 ('hermes/verification.json','cases',[])]:
            self.store();file=self.root/path;data=json.loads(file.read_text());data[field]=value;file.write_text(json.dumps(data))
            with self.subTest(path=path),self.assertRaises(AssertionError):self.build()

    def test_missing_review_file_refuses(self):
        (self.root/'hermes/manual-reply-reviews.json').unlink()
        with self.assertRaises(AssertionError):self.build()


if __name__=='__main__':
    unittest.main()
