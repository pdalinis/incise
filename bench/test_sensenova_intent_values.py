import json
from pathlib import Path
import subprocess
import unittest
from sensenova_test_plugin_v1 import load_helper

_values=load_helper('intent_values')
typed_assignments,mismatch=_values.typed_assignments,_values.mismatch


class IntentValueTests(unittest.TestCase):
    def test_explicit_values_refuse_double_encoding_without_changing_data(self):
        assignment=typed_assignments('In notes.md, add frontmatter keys title (string "alpha") and enabled (boolean true). Preserve the body exactly.')
        self.assertIsNone(mismatch(assignment,{'action':'set','key':'title','value':'alpha'}))
        args={'action':'set','key':'title','value':'"alpha"'}
        before=json.dumps(args,sort_keys=True)
        self.assertIn('No edit was performed',mismatch(assignment,args))
        self.assertEqual(json.dumps(args,sort_keys=True),before)
        self.assertIsNotNone(mismatch(assignment,{'action':'set','key':'enabled','value':1}))
        self.assertIsNone(mismatch(assignment,{'action':'set','key':[]}))
        quoted=typed_assignments('Set frontmatter key title (string "\\\"quoted\\\"").')
        self.assertIsNone(mismatch(quoted,{'action':'set','key':'title','value':'"quoted"'}))

    def test_ambiguous_conditional_and_unsupported_syntax_remain_unbound(self):
        for prompt in [
            'Do not add frontmatter key title (string "alpha").',
            'Ask me before setting frontmatter key title (string "alpha").',
            'Example: add frontmatter key title (string "alpha").',
            'Add frontmatter keys title (string "alpha") and title (string "beta").',
            'Add frontmatter key title (string "alpha"). Actually set title to beta.',
            'Add frontmatter key jobs (integer 9007199254740993).',
            'Add frontmatter key jobs (integer '+str(10**400)+').',
            'Add frontmatter key enabled (boolean 1).',
        ]:
            self.assertIsNone(typed_assignments(prompt),prompt)

    def test_cross_host_parser_and_refusal_parity(self):
        values=[('string','alpha'),('string',''),('string','with "quotes"'),('string','x) and y (string z'),
            ('string','a,b / 更新 😀'),('integer',0),('integer',-42),('number',1.25),('boolean',True),('null',None)]
        cases=[]
        for index,(kind,value) in enumerate(values):
            prompt='In notes.md, add frontmatter key field'+str(index)+' ('+kind+' '+json.dumps(value)+'). Preserve the body.'
            for candidate in [value,None,True,1,'"alpha"']:
                cases.append({'prompt':prompt,'args':{'action':'set','key':'field'+str(index),'value':candidate}})
        script="""import {typedAssignments,mismatch} from './plugins/pi/extension/intent-values.ts';
let input='';for await(const part of process.stdin)input+=part;
console.log(JSON.stringify(JSON.parse(input).map(c=>{const a=typedAssignments(c.prompt);return {assignment:a??null,blocked:!!mismatch(a,c.args)};})));"""
        result=subprocess.run(['node','--experimental-strip-types','--input-type=module','-e',script],
            input=json.dumps(cases),cwd=Path(__file__).resolve().parents[1],text=True,capture_output=True,check=True)
        actual=json.loads(result.stdout)
        expected=[{'assignment':typed_assignments(c['prompt']),'blocked':bool(mismatch(typed_assignments(c['prompt']),c['args']))} for c in cases]
        self.assertEqual(actual,expected)
        self.assertTrue(all(x['assignment'] is not None for x in actual))


if __name__=='__main__':unittest.main()
