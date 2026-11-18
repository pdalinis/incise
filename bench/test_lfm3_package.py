import unittest
import copy
import lfm3_package as c

class PackageTests(unittest.TestCase):
    def setUp(self):
        self.targets=copy.deepcopy(c.TARGETS)
        self.tasks=c.load_tasks()
        c.TARGETS.update({condition:{t['id']:None for t in self.tasks} for condition in c.CONDITIONS})
    def tearDown(self):
        c.TARGETS.clear();c.TARGETS.update(self.targets)
    def test_populations_and_prompt_are_explicit(self):
        self.assertEqual(len(self.tasks),28)
        self.assertEqual(sum(bool(t.get('fallback')) for t in self.tasks),4)
        self.assertEqual(c.SEEDS,(1401,))
        self.assertTrue(all(c.prompt_for(t).startswith('In `') and 'Use report_table' not in c.prompt_for(t) for t in self.tasks))
    def test_preflight_trace_prefix_does_not_change_package_provenance(self):
        from types import SimpleNamespace
        self.assertEqual(c.packages(SimpleNamespace(prefix='unused_preflight')), c.packages())
    def test_grader_reads_actual_query_result_without_submission_tool(self):
        t=next(t for t in self.tasks if t['id']=='fresh-read-high-priority')
        before=(c.ROOT/t['fixture']).read_text()
        report=c.d.original.report_for(t)
        row={'tool_results':[{'name':'table_query','details':{'rows':report},'is_error':False}]}
        self.assertEqual(c.package_outcome(t,row,before,before)['outcome'],'correct')
        row['tool_results'][0]['details']['rows']={**report,'matched':99}
        self.assertNotEqual(c.package_outcome(t,row,before,before)['outcome'],'correct')
    def test_query_menu_and_prompt_capsules(self):
        t=self.tasks[0]
        for condition in c.CONDITIONS:c.TARGETS[condition][t['id']]='table_add_row_target'
        def payload(names):return {'model':c.d.original.MODEL_ID,'seed':1401,'max_tokens':8192,**c.sampling.settings('original'),'messages':[{'role':'user','content':c.prompt_for(t)}],'tools':[{'function':{'name':n}} for n in names]}
        self.assertEqual(c.verify_requests([payload(['read','table_add_row_target'])],t,'candidate-package',1401),[])
        self.assertTrue(c.verify_requests([payload(['read','write','table_add_row_target'])],t,'candidate-package',1401))
        self.assertEqual(c.verify_requests([payload(['read','edit','write','table_add_row_target'])],t,'baseline-package',1401),[])
    def test_final_answer_literal_check_does_not_credit_missing_or_wrong_values(self):
        t=next(t for t in self.tasks if t['id']=='fresh-read-escaped-pipe')
        message=lambda s:[{'role':'assistant','content':[{'type':'text','text':s}]}]
        self.assertTrue(c.answer_check(t,message('east \\| west'))['passed'])
        self.assertFalse(c.answer_check(t,message('east | west'))['passed'])
        self.assertFalse(c.answer_check(t,[])['passed'])
    def test_fallback_is_not_pooled_into_supported_accuracy(self):
        self.assertTrue(all(t.get('fallback') for t in self.tasks[-4:]))
        self.assertEqual(c.summarize({})['expected_sessions'],56)
        self.assertEqual(c.summarize({})['cells']['strict']['candidate-package']['n'],0)

if __name__=='__main__':unittest.main()
