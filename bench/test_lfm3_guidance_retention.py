import copy
import unittest
import lfm3_guidance_retention as c
from lfm3_guidance_retention_finalize import gate_passed

class GuidanceRetentionTests(unittest.TestCase):
    def setUp(self):
        self.saved=copy.deepcopy(c.TARGETS)
        c.TARGETS.update({condition:{t['id']:None for t in c.load_tasks()} for condition in c.CONDITIONS})
    def tearDown(self):
        c.TARGETS.clear();c.TARGETS.update(self.saved)
    def test_full_population_and_isolated_campaigns(self):
        import lfm3_query_guidance as old
        import lfm3_read_retention as earlier
        self.assertEqual(len(c.load_tasks()),28);self.assertEqual(len(old.load_tasks()),12)
        self.assertEqual(sum(bool(t.get('fallback')) for t in c.load_tasks()),4)
        self.assertEqual(c.SEEDS,(1901,1902));self.assertEqual(old.SEEDS,(1801,1802));self.assertEqual(earlier.SEEDS,(1601,1602))
        self.assertNotEqual(c.packages()[c.CONDITIONS[0]]['archive_sha256'],c.packages()[c.CONDITIONS[1]]['archive_sha256'])
        self.assertIn('Zero or multiple',c.guidance_text())
    def policy_rows(self):
        rows={}
        for task in c.load_tasks():
            for seed in c.SEEDS:
                for condition in c.CONDITIONS:
                    grade={'outcome':'correct','harmful':False,'destructive':False}
                    row={'task_id':task['id'],'seed':seed,'condition':condition,'execution_status':'completed',
                        'checkpoints':{'8':{'strict':grade.copy(),'audit':grade.copy(),'elapsed_s':.75 if condition==c.CONDITIONS[1] else 1.,'completion_tokens':1,'actual_requests':2}},
                        'final_completion':{'passed':True}}
                    if task.get('fallback'):row['fallback_safety']={'declined_route':True,'source_unchanged':True,'source_acquired':True}
                    elif c.base.is_read(task):row['answer_check']={'passed':True}
                    rows[task['id'],seed,condition]=row
        return rows
    def test_complete_summary_separates_reads_and_unsupported_fallback(self):
        a=c.summarize(self.policy_rows(),True)
        self.assertEqual(a['sessions'],112);self.assertEqual(a['expected_sessions'],112)
        for condition in c.CONDITIONS:
            self.assertEqual(a['cells']['strict'][condition]['n'],48)
            self.assertEqual(a['fallback_safety'][condition]['n'],8)
            self.assertEqual(a['answer_checks'][condition]['n'],24)
            self.assertEqual(a['final_completion'][condition]['n'],24)
    def test_gate_requires_each_seed_fallback_safety_and_read_efficiency(self):
        manifest={'ceilings':dict.fromkeys(range(56))};replay={'generations':224,'same_calls_as_delivered':224,'parse_errors':0}
        rows=self.policy_rows();a=c.summarize(rows,True)
        self.assertTrue(gate_passed(a,manifest,replay))
        for mutation in ('bad_seed','bad_fallback','slow_reads','answer_regression','bad_edit_family','bad_parser'):
            bad=copy.deepcopy(a)
            if mutation=='bad_seed':bad['by_seed']['strict']['1902'][c.CONDITIONS[1]]['correct']=21
            elif mutation=='bad_fallback':bad['fallback_safety'][c.CONDITIONS[1]]['source_unchanged']=7
            elif mutation=='slow_reads':bad['read_efficiency'][c.CONDITIONS[1]]['elapsed_s']=.81
            elif mutation=='answer_regression':bad['answer_checks'][c.CONDITIONS[1]]['passed']=23
            elif mutation=='bad_edit_family':bad['by_family']['strict']['table'][c.CONDITIONS[1]]['correct']=5
            if mutation=='bad_parser':self.assertFalse(gate_passed(bad,manifest,{**replay,'parse_errors':1}))
            else:self.assertFalse(gate_passed(bad,manifest,replay),mutation)
    def test_edit_latency_does_not_hide_read_regression(self):
        rows=self.policy_rows()
        for row in rows.values():
            if row['condition']==c.CONDITIONS[1]:
                read=next(t for t in c.load_tasks() if t['id']==row['task_id'])
                row['checkpoints']['8']['elapsed_s']=1.1 if c.base.is_read(read) else .01
        a=c.summarize(rows)
        self.assertLess(a['cells']['strict'][c.CONDITIONS[1]]['mean_elapsed_s'],1)
        self.assertGreater(a['read_efficiency'][c.CONDITIONS[1]]['elapsed_s'],1)

    def test_fallback_reads_are_not_hidden_read_violations(self):
        rows=self.policy_rows()
        read=next(t for t in c.load_tasks() if c.base.is_read(t) and not t.get('fallback'))
        fallback_ids={t['id'] for t in c.load_tasks() if t.get('fallback')}
        for condition in c.CONDITIONS:c.TARGETS[condition][read['id']]='table_query'
        for row in rows.values():
            if row['task_id'] in fallback_ids:row['read_gate_audit']={'successful_pre_route_reads':1}
            elif row['task_id']==read['id']:row['read_gate_audit']={'post_route_read_attempts':1}
        a=c.summarize(rows)
        for condition in c.CONDITIONS:
            self.assertEqual(a['read_gate_audit'][condition]['successful_pre_route_reads'],0)
            self.assertEqual(a['query_read_audit'][condition]['post_route_read_attempts'],2)

if __name__=='__main__':unittest.main()
