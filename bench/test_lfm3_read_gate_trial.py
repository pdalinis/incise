import copy
import unittest
import lfm3_read_gate_trial as c

class ReadGateTrialTests(unittest.TestCase):
    def setUp(self):
        self.saved=copy.deepcopy(c.TARGETS)
        c.TARGETS.update({condition:{t['id']:'table_query' if c.base.is_read(t) else 'frontmatter_clear' for t in c.load_tasks()} for condition in c.CONDITIONS})
    def tearDown(self):c.TARGETS.clear();c.TARGETS.update(self.saved)
    def test_import_does_not_reconfigure_the_prior_campaign(self):
        import lfm3_package as prior
        self.assertEqual(prior.CONDITIONS,('baseline-package','candidate-package'))
        self.assertEqual(len(prior.load_tasks()),28)
    def test_prespecified_failure_panel_and_same_package(self):
        self.assertEqual(len(c.load_tasks()),9)
        self.assertEqual(sum(c.base.is_read(t) for t in c.load_tasks()),7)
        self.assertEqual(c.SEEDS,(1501,1502))
        self.assertEqual(c.packages()[c.CONDITIONS[0]],c.packages()[c.CONDITIONS[1]])
    def payload(self,task,names):
        return {'model':c.d.original.MODEL_ID,'seed':1501,'max_tokens':8192,**c.base.sampling.settings('original'),
                'messages':[{'role':'user','content':c.base.prompt_for(task)}],'tools':[{'function':{'name':n}} for n in names]}
    def test_read_hidden_at_first_request_then_allowed_after_success(self):
        task=c.load_tasks()[2]
        p=self.payload(task,['table_query']);read=self.payload(task,['read'])
        self.assertEqual(c.verify_requests([p,read],task,c.CONDITIONS[1],1501),[])
        self.assertTrue(c.verify_requests([read],task,c.CONDITIONS[1],1501))
        self.assertEqual(c.verify_requests([self.payload(task,['read','table_query']),read],task,c.CONDITIONS[0],1501),[])
    def test_read_execution_is_partitioned_at_success_not_attempt(self):
        messages=[{'role':'assistant','content':[{'type':'toolCall','name':'read'}]},
                  {'role':'toolResult','toolName':'read','isError':True},
                  {'role':'toolResult','toolName':'table_query'},
                  {'role':'assistant','content':[{'type':'toolCall','name':'read'}]},
                  {'role':'toolResult','toolName':'read'}]
        counts=c.partition_reads(messages,'table_query')
        self.assertEqual(counts,{'pre_route_read_attempts':1,'post_route_read_attempts':1,'successful_pre_route_reads':0,'successful_post_route_reads':1})
    def test_targeted_summary_population(self):
        result=c.summarize({})
        self.assertEqual(result['expected_sessions'],36)
        self.assertEqual(result['answer_checks'][c.CONDITIONS[1]]['n'],0)

if __name__=='__main__':unittest.main()
