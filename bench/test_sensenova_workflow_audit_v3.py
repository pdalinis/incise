import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from sensenova_workflow_audit_v3 import audit


class InspectionAuditTests(unittest.TestCase):
    def fixture(self,pool):
        hashes=[hashlib.sha256(s).hexdigest() for s in [b'old',b'intermediate',b'new']]
        values=[]
        for i in range(2):
            values.append({'path':'a.md','changed':True,'hash':hashes[i+1],
                'inspection':{'schema_version':1,'source':'incise','path':'a.md','hash':hashes[i],'guarded':True,'readers':['keys'],
                              'reports':[{'ok':True,'path':'a.md','hash':hashes[i]}]},
                'verification':{'verified':True,'report':{'hash':hashes[i+1],'status':'clean','findings':[]}}})
        row={'case_id':'case','turn':1,'work':str(pool/'work'),'prompt':'Set frontmatter in a.md.','wrong_documents':[],'unexpected_changes':[],
             'exit_code':0,'wire_ok':True,'session_continuity':True,'tool_calls':[{'id':'hermes-0'},{'id':'hermes-1'}],
             'tool_results':[],'documents':{'a.md':'new'},'initial_documents':{'a.md':'old'},'initial_tree':{'a.md':hashes[0]},'final_tree':{'a.md':hashes[2]}}
        (pool/'raw.jsonl').write_text(json.dumps(row)+'\n');(pool/'plan.json').write_text(json.dumps({'cases':[{'turns':[{}]}]}))
        return values

    def requests(self,pool,values):
        tools=[{'function':{'name':name}} for name in ['read_file','terminal','frontmatter_edit']];messages=[];requests=[]
        requests.append({'case':'case','turn':1,'payload':{'tools':tools,'messages':[]}})
        for i,value in enumerate(values):
            messages.extend([{'role':'assistant','tool_calls':[{'id':str(i),'function':{'name':'frontmatter_edit'}}]},
                             {'role':'tool','tool_call_id':str(i),'content':json.dumps(value)}])
            requests.append({'case':'case','turn':1,'payload':{'tools':tools,'messages':copy.deepcopy(messages)}})
        (pool/'requests.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in requests))

    def test_input_hash_chain_and_actual_reader_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            pool=Path(directory);values=self.fixture(pool);self.requests(pool,values)
            self.assertEqual(audit(pool,'hermes')['errors'],[])
            for fault in ['unguarded','wrong_input','wrong_path']:
                bad=copy.deepcopy(values)
                if fault=='unguarded':bad[1]['inspection']['guarded']=False
                if fault=='wrong_input':
                    bad[1]['inspection']['hash']=bad[0]['inspection']['hash'];bad[1]['inspection']['reports'][0]['hash']=bad[0]['inspection']['hash']
                if fault=='wrong_path':bad[1]['inspection']['reports'][0]['path']='other.md'
                self.requests(pool,bad)
                self.assertTrue(any('guarded structural inspection' in str(e) for e in audit(pool,'hermes')['errors']),fault)


if __name__=='__main__':unittest.main()
