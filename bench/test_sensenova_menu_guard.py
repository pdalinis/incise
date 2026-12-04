import json
from pathlib import Path
import subprocess
import unittest
from sensenova_pi_everyday_v9 import missing_direct_tools

ROOT=Path(__file__).resolve().parents[1]


class MenuGuardTests(unittest.TestCase):
    def test_observer_matches_actual_exported_guidance_and_rejects_wrong_menu(self):
        guidance=subprocess.check_output(['node','--experimental-strip-types','--input-type=module','-e',
            "import {WORKFLOW_GUIDANCE} from './bench/sensenova_pi_inspection_v1.ts';process.stdout.write(WORKFLOW_GUIDANCE)"],cwd=ROOT,text=True)
        payload={'messages':[{'role':'system','content':guidance},{'role':'user','content':[{'type':'text','text':'Set frontmatter in a.md.'}]}],
                 'tools':[{'type':'function','function':{'name':name}} for name in ['read','bash','frontmatter_edit']]}
        self.assertEqual(missing_direct_tools(payload,[]),[])
        bad=json.loads(json.dumps(payload));bad['messages'][0]['content']='unconfigured'
        self.assertIn('one exact-ID SenseNova workflow guidance block',missing_direct_tools(bad,[]))
        bad=json.loads(json.dumps(payload));bad['tools'].append({'type':'function','function':{'name':'table_edit'}})
        self.assertIn('current-family owned mutation menu',missing_direct_tools(bad,[]))


if __name__=='__main__':unittest.main()
