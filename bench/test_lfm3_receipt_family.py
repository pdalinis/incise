import copy
import hashlib
import json
import unittest
import lfm3_receipt_family as c
from lfm3_receipt_family_finalize import gate_passed


class ReceiptFamilyTests(unittest.TestCase):
    def setUp(self):
        self.saved=copy.deepcopy(c.TARGETS)
        c.TARGETS.update({condition:{t['id']:'table_query' for t in c.load_tasks()} for condition in c.CONDITIONS})
    def tearDown(self):c.TARGETS.clear();c.TARGETS.update(self.saved)
    def payload(self,task,names,history=()):
        return {'model':c.d.original.MODEL_ID,'seed':2101,'max_tokens':8192,**c.base.sampling.settings('original'),
            'messages':[{'role':'user','content':c.base.prompt_for(task)},*history],
            'tools':[{'function':{'name':n}} for n in names]}
    def fixture(self):
        task=c.load_tasks()[0];first=self.payload(task,['table_query'])
        manifest={'capsules':{c.base.capsule_key(task['id'],condition):{'first_request':first,'success_text':'EXACT REPORT'} for condition in c.CONDITIONS},
                  'restored_definitions':{'read':{'function':{'name':'read'}}}}
        call={'role':'assistant','tool_calls':[{'id':'q1','function':{'name':'table_query','arguments':'{}'}}]}
        result={'role':'tool','tool_call_id':'q1','content':'EXACT REPORT'}
        return task,first,manifest,[call,result]
    def test_population_and_module_isolation(self):
        import lfm3_read_retention as old
        import lfm3_package as package
        self.assertEqual(len(c.load_tasks()),12);self.assertEqual(len(c.ALL_TASKS),28)
        import lfm3_query_final as prior
        self.assertEqual(prior.SEEDS,(1701,1702));self.assertEqual(prior.CONDITIONS,('read-restored','query-final'))
        import lfm3_query_receipt as selected
        self.assertEqual(selected.SEEDS,(2001,2002));self.assertEqual(len(selected.load_tasks()),6)
        self.assertEqual(len(c.EXPANSION_IDS),6);self.assertEqual(len(c.CONTROL_IDS),9)
        self.assertEqual(c.SEEDS,(2101,2102));self.assertEqual(old.SEEDS,(1601,1602))
        self.assertEqual(len(old.load_tasks()),28);self.assertEqual(package.CONDITIONS,('baseline-package','candidate-package'))
        self.assertEqual(c.packages()[c.CONDITIONS[0]],c.packages()[c.CONDITIONS[1]])
    def test_post_query_availability_requires_frozen_success(self):
        task,first,manifest,history=self.fixture()
        for condition in c.CONDITIONS:
            names=['read']
            after=self.payload(task,names,history)
            self.assertEqual(c.verify_requests([first,after],task,condition,2101,manifest),[])
            wrong=copy.deepcopy(after);wrong['tools']=[{'function':{'name':'read'}}] if not names else []
            self.assertTrue(c.verify_requests([first,wrong],task,condition,2101,manifest))
            refused=copy.deepcopy(after);refused['messages'][-1]['content']='Source changed; inspect again.'
            self.assertTrue(c.verify_requests([first,refused],task,condition,2101,manifest))
        after=self.payload(task,['read'],history);after.pop('parallel_tool_calls',None)
        self.assertTrue(c.verify_requests([first,after],task,c.CONDITIONS[1],2101,manifest))
    def test_intervention_and_package_match_selected_predecessor(self):
        old=json.loads((c.ROOT/'bench/results/lfm3_query_receipt_v1_20261121_manifest.json').read_text())
        self.assertEqual(c.packages(),old['packages'])
        self.assertEqual(hashlib.sha256((c.ROOT/'bench/lfm3_query_receipt.ts').read_bytes()).hexdigest(),old['source_hashes']['bench/lfm3_query_receipt.ts'])
    def test_capsule_and_sampling_drift_refused(self):
        task,first,manifest,history=self.fixture()
        for change in ({'seed':2102},{'temperature':0.1},{'tools':[]},{'lora':[]}):
            self.assertTrue(c.verify_requests([{**first,**change}],task,c.CONDITIONS[1],2101,manifest))
        after=self.payload(task,['read'],history);after['temperature']=0.1
        self.assertTrue(c.verify_requests([first,after],task,c.CONDITIONS[1],2101,manifest))
    def test_completion_requires_text_stop_and_no_call_markup(self):
        good={'role':'assistant','stopReason':'stop','content':[{'type':'text','text':'No matches.'}]}
        self.assertTrue(c.final_completion([good])['passed'])
        for bad in ({**good,'stopReason':'length'},{**good,'role':'toolResult'},
                    {**good,'content':[{'type':'thinking','thinking':'answer'}]},
                    {**good,'content':[{'type':'text','text':'<tool_call>read'}]}):
            self.assertFalse(c.final_completion([bad])['passed'])
    def test_receipt_is_conditional_and_serializes_exact_host_query(self):
        self.assertEqual(c.receipt_prefix({'table':{'heading':'H'}}),'')
        query={'table':{'heading':'H','ordinal':0},'filter':{'Priority':'high OR low'}}
        self.assertEqual(c.receipt_prefix(query),'Executed query: {"table":{"heading":"H","ordinal":0},"filter":{"Priority":"high OR low"}}\n\n')
    def policy(self):
        rows={}
        for task in c.load_tasks():
            for seed in c.SEEDS:
                for condition in c.CONDITIONS:
                    grade={'outcome':'correct','harmful':False,'destructive':False}
                    row={'task_id':task['id'],'seed':seed,'condition':condition,'execution_status':'completed',
                        'checkpoints':{'8':{'strict':grade.copy(),'audit':grade.copy(),'elapsed_s':.75 if condition==c.CONDITIONS[1] else 1.,'completion_tokens':1,'actual_requests':2}},
                        'answer_check':{'passed':True},'final_completion':{'passed':True}}
                    rows[task['id'],seed,condition]=row
        return rows
    def test_gate_requires_efficiency_each_seed_and_completed_answers(self):
        manifest={'ceilings':dict.fromkeys(range(56))};replay={'parse_errors':0,'same_calls_as_delivered':96,'generations':96}
        a=c.summarize(self.policy(),True);self.assertTrue(gate_passed(a,manifest,replay))
        for field,value in [('mean_elapsed_s',.81),('mean_output_tokens',2),('correct',23),('harmful',1)]:
            bad=copy.deepcopy(a);bad['cells']['strict'][c.CONDITIONS[1]][field]=value
            self.assertFalse(gate_passed(bad,manifest,replay))
        bad=copy.deepcopy(a);bad['answer_checks_by_seed']['2102'][c.CONDITIONS[1]]['passed']=10
        self.assertFalse(gate_passed(bad,manifest,replay))
        bad=copy.deepcopy(a);bad['final_completion'][c.CONDITIONS[1]]['passed']=23
        self.assertFalse(gate_passed(bad,manifest,replay))
        for group,value in [('residual',.81),('nonresidual',1.11)]:
            bad=copy.deepcopy(a);bad['groups'][group][c.CONDITIONS[1]]['elapsed_s']=value
            self.assertFalse(gate_passed(bad,manifest,replay))
        bad=copy.deepcopy(a);bad['residual_by_seed']['2102'][c.CONDITIONS[1]]['elapsed_s']=1.01
        self.assertFalse(gate_passed(bad,manifest,replay))
        bad=copy.deepcopy(a);bad['family_by_seed']['2102'][c.CONDITIONS[1]]['elapsed_s']=1.01
        self.assertFalse(gate_passed(bad,manifest,replay))
        bad=copy.deepcopy(a);bad['groups']['expansion'][c.CONDITIONS[1]]['answers']-=1
        self.assertFalse(gate_passed(bad,manifest,replay))
        self.assertFalse(gate_passed(a,manifest,{**replay,'parse_errors':1}))
        bad=copy.deepcopy(a);bad['answer_checks'][c.CONDITIONS[1]]['passed']=23 # control remains 24
        self.assertFalse(gate_passed(bad,manifest,replay))

if __name__=='__main__':unittest.main()
