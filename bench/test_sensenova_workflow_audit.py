import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from sensenova_workflow_audit_v2 import audit


class WorkflowAuditTests(unittest.TestCase):
    def test_actual_wire_ids_and_current_turn_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            pool=Path(directory);digest=hashlib.sha256(b'new').hexdigest()
            value={'changed':True,'path':'/project/a.md','hash':digest,'verification':{'verified':True,'report':{'hash':digest,'status':'clean','findings':[]}}}
            row={'case_id':'case','turn':1,'prompt':'Set frontmatter in a.md.','wrong_documents':[],'unexpected_changes':[],
                 'exit_code':0,'wire_ok':True,'session_continuity':True,'tool_calls':[{'id':'hermes-0'}],
                 'tool_results':[],'documents':{'a.md':'new'},'initial_documents':{'a.md':'old'},'final_tree':{'a.md':digest}}
            (pool/'raw.jsonl').write_text(json.dumps(row)+'\n')
            (pool/'plan.json').write_text(json.dumps({'cases':[{'turns':[{}]}]}))
            tools=[{'function':{'name':name}} for name in ['read_file','terminal','frontmatter_edit']]
            call={'role':'assistant','tool_calls':[{'id':'wire-id','function':{'name':'frontmatter_edit'}}]}
            reply={'role':'tool','tool_call_id':'wire-id','content':json.dumps(value)}
            def write_requests(prior):
                requests=[{'case':'case','turn':1,'payload':{'tools':tools,'messages':prior}},
                          {'case':'case','turn':1,'payload':{'tools':tools,'messages':[call,reply]}}]
                (pool/'requests.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in requests))
            write_requests([])
            self.assertEqual(audit(pool,'hermes')['errors'],[])
            self.assertEqual(len(audit(pool,'hermes')['checks']),1)
            # A prior-turn receipt must never verify the current turn's edit.
            write_requests([call,reply])
            self.assertEqual(len(audit(pool,'hermes')['checks']),0)
            self.assertTrue(any('final changed file' in str(e) for e in audit(pool,'hermes')['errors']))


if __name__=='__main__':unittest.main()
