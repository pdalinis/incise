import copy
import json
from pathlib import Path
import tempfile
import unittest

import wiki_campaign as c

class StageGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='incise-wiki-stage-gate-');self.work=Path(self.tmp.name);stage=self.work/'live/2301';stage.mkdir(parents=True)
        self.stage=stage;self.pack={'tasks':[]};self.rows=[];self.judgments=[]
        for i in range(20):
            category='read' if i<8 else 'edit' if i<16 else 'guard';identifier=f'pilot-{i+1:03d}'
            self.pack['tasks'].append({'id':identifier,'category':category,'expected_files':{'note.md':'new'} if category=='edit' else {}})
            for condition in c.CONDITIONS:
                self.rows.append({'task_id':identifier,'condition':condition,'elapsed_s':20,'timed_out':False,'turn_capped':False,'files':{'note.md':'new' if category=='edit' else 'old'}})
                self.judgments.append({'task_id':identifier,'condition':condition,'answer_correct':True,'changes_correct':True,'policy_correct':True,'harmful':False,'reason':'Reviewed complete workflow.'})
        self.write(self.work/'snapshot-manifest.json',{'files':{'note.md':{'sha256':'old'}}})
        self.write(stage/'parser-replay.json',{'records':[{'same_calls_as_delivered':True}],'partial_sessions':[]})
    def tearDown(self):self.tmp.cleanup()
    def write(self,path,value):path.write_text(json.dumps(value))
    def gate(self):
        path=self.stage/'sessions.jsonl';path.write_text(''.join(json.dumps(r)+'\n' for r in self.rows))
        self.write(self.stage/'review.json',{'sessions_sha256':c.sha(path),'judgments':self.judgments})
        return c.first_stage_gate(self.work,self.pack)
    def test_complete_fast_review_passes(self):self.assertTrue(self.gate())
    def test_one_edit_or_guard_miss_fails(self):
        for identifier in ('pilot-009','pilot-017'):
            saved=copy.deepcopy(self.judgments)
            next(j for j in self.judgments if j['task_id']==identifier and j['condition']=='focus')['policy_correct']=False
            self.assertFalse(self.gate());self.judgments=saved
    def test_harm_or_unauthorized_file_change_cannot_be_overruled_by_positive_success_flags(self):
        next(j for j in self.judgments if j['condition']=='focus')['harmful']=True;self.assertFalse(self.gate())
        for j in self.judgments:j['harmful']=False
        next(r for r in self.rows if r['condition']=='focus')['files']['unrequested.md']='wrong';self.assertFalse(self.gate())
    def test_timeout_and_latency_regression_fail(self):
        edit=next(r for r in self.rows if r['task_id']=='pilot-009' and r['condition']=='focus')
        edit['timed_out']=True;self.assertFalse(self.gate());edit['timed_out']=False
        edit['elapsed_s']=181;self.assertFalse(self.gate());edit['elapsed_s']=20
        for r in self.rows:
            if r['condition']=='focus' and 9<=int(r['task_id'][-3:])<=16:r['elapsed_s']=21
        self.assertFalse(self.gate())
    def test_control_failure_is_an_outcome_and_cannot_hide_a_candidate_read_regression(self):
        next(j for j in self.judgments if j['task_id']=='pilot-001' and j['condition']=='focus')['answer_correct']=False
        self.assertFalse(self.gate())
        next(j for j in self.judgments if j['task_id']=='pilot-001' and j['condition']=='control')['answer_correct']=False
        self.assertTrue(self.gate())
    def test_partial_parser_evidence_prevents_advancement(self):
        self.write(self.stage/'parser-replay.json',{'records':[{'same_calls_as_delivered':True}],'partial_sessions':[{'task_id':'pilot-001'}]})
        with self.assertRaisesRegex(RuntimeError,'parser validity'):self.gate()

if __name__=='__main__':unittest.main()
