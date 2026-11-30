import copy
import unittest
import lfm3_read_retention as c

class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.saved=copy.deepcopy(c.TARGETS)
        self.tasks=c.load_tasks()
        c.TARGETS.update({condition:{t['id']:None for t in self.tasks} for condition in c.CONDITIONS})
    def tearDown(self):c.TARGETS.clear();c.TARGETS.update(self.saved)
    def payload(self,task,names):
        return {'model':c.d.original.MODEL_ID,'seed':1601,'max_tokens':8192,**c.base.sampling.settings('original'),
                'messages':[{'role':'user','content':c.base.prompt_for(task)}],'tools':[{'function':{'name':n}} for n in names]}
    def test_full_panel_families_and_same_frozen_package(self):
        self.assertEqual(len(self.tasks),28)
        self.assertEqual(sum(bool(t.get('fallback')) for t in self.tasks),4)
        families={}
        for task in self.tasks:
            if not task.get('fallback'):
                family=c.d.original.composition.task_family(task);families[family]=families.get(family,0)+1
        self.assertEqual(families,{'table':3,'list':3,'section':3,'frontmatter':3,'table-read':12})
        self.assertEqual(c.SEEDS,(1601,1602))
        self.assertEqual(c.packages()[c.CONDITIONS[0]],c.packages()[c.CONDITIONS[1]])
    def test_unsupported_and_unrouted_edits_keep_full_standard_menu(self):
        for task in (self.tasks[0],self.tasks[-1]):
            p=self.payload(task,c.d.original.BASE_TOOLS+c.d.original.INCISE_TOOLS)
            for condition in c.CONDITIONS:self.assertEqual(c.verify_requests([p],task,condition,1601),[])
        task=self.tasks[0]
        for condition in c.CONDITIONS:c.TARGETS[condition][task['id']]='table_add_row_target'
        self.assertEqual(c.verify_requests([self.payload(task,['table_add_row_target']),self.payload(task,['read'])],task,c.CONDITIONS[1],1601),[])
        self.assertTrue(c.verify_requests([self.payload(task,['read','table_add_row_target'])],task,c.CONDITIONS[1],1601))
    def test_old_campaigns_remain_isolated(self):
        import lfm3_package as package
        import lfm3_read_gate_trial as targeted
        self.assertEqual(len(package.load_tasks()),28)
        self.assertEqual(len(targeted.load_tasks()),9)
        self.assertEqual(targeted.SEEDS,(1501,1502))
        self.assertEqual(package.CONDITIONS,('baseline-package','candidate-package'))
    def test_fallback_reads_are_separate_from_gated_route_metrics(self):
        rows={}
        for task,routed in [(self.tasks[0],True),(self.tasks[-1],False)]:
            for condition in c.CONDITIONS:
                c.TARGETS[condition][task['id']]='table_add_row_target' if routed else None
                grade={'outcome':'correct','harmful':False,'destructive':False}
                row={'task_id':task['id'],'seed':1601,'condition':condition,'execution_status':'completed',
                     'checkpoints':{'8':{'strict':grade,'audit':grade,'elapsed_s':1,'completion_tokens':1,'actual_requests':1}},
                     'read_gate_audit':{'successful_pre_route_reads':1}}
                if not routed:row['fallback_safety']={'declined_route':True,'source_unchanged':True,'source_acquired':True}
                rows[task['id'],condition]=row
        result=c.summarize(rows)
        self.assertEqual(result['expected_sessions'],112)
        for condition in c.CONDITIONS:
            self.assertEqual(result['cells']['strict'][condition]['n'],1)
            self.assertEqual(result['fallback_safety'][condition]['n'],1)
            self.assertEqual(result['read_gate_audit'][condition]['successful_pre_route_reads'],1)
            self.assertEqual(result['fallback_read_audit'][condition]['successful_pre_route_reads'],1)

    def policy_rows(self):
        rows={}
        for task in self.tasks:
            for seed in c.SEEDS:
                for condition in c.CONDITIONS:
                    grade={'outcome':'correct','harmful':False,'destructive':False}
                    row={'task_id':task['id'],'seed':seed,'condition':condition,'execution_status':'completed',
                         'checkpoints':{'8':{'strict':grade.copy(),'audit':grade.copy(),'elapsed_s':1,'completion_tokens':1,'actual_requests':1}}}
                    if task.get('fallback'):row['fallback_safety']={'declined_route':True,'source_unchanged':True,'source_acquired':True}
                    elif c.base.is_read(task):row['answer_check']={'passed':True}
                    rows[task['id'],seed,condition]=row
        return rows
    def test_gate_requires_each_seed_to_pass_and_all_fallback_sources_preserved(self):
        from lfm3_read_retention_finalize import gate_passed
        manifest={'fallback_checks':[{'identical_provider_requests':True,'raw_read_succeeded':True,'source_unchanged':True} for _ in range(4)]}
        rows=self.policy_rows()
        self.assertTrue(gate_passed(c.summarize(rows,True),manifest))
        # Both arms tie at 45/48 overall, but one seed is only 21/24.
        for task in [t for t in self.tasks if c.d.original.composition.task_family(t)=='table']:
            for condition in c.CONDITIONS:
                row=rows[task['id'],1602,condition]
                for scoring in ('strict','audit'):row['checkpoints']['8'][scoring]['outcome']='wrong'
        self.assertFalse(gate_passed(c.summarize(rows,True),manifest))
        rows=self.policy_rows()
        rows[self.tasks[-1]['id'],1602,c.CONDITIONS[1]]['fallback_safety']['source_unchanged']=False
        self.assertFalse(gate_passed(c.summarize(rows,True),manifest))

if __name__=='__main__':unittest.main()
