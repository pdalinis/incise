import json
from pathlib import Path
import subprocess
import unittest
from sensenova_test_plugin_v1 import load_helper
from sensenova_intent_values_v1 import typed_assignments as previous_typed,mismatch as previous_mismatch

_values=load_helper('intent_values')
list_text,list_mismatch=_values.list_text,_values.list_mismatch
typed_assignments,mismatch=_values.typed_assignments,_values.mismatch


class ItemValueTests(unittest.TestCase):
    def test_case_and_marker_changes_are_refused_without_normalization(self):
        prompt='Add an unchecked task "verify local snapshot" at the end of Everyday maintenance > Tasks in README.md. Preserve the existing tasks and other sections.'
        expected=list_text(prompt);self.assertEqual(expected,'verify local snapshot')
        for text in ['Verify local snapshot','- [ ] verify local snapshot']:
            args={'action':'add-item','text':text};before=dict(args)
            self.assertIn('No edit was performed',list_mismatch(expected,args));self.assertEqual(args,before)
        self.assertIsNone(list_mismatch(expected,{'action':'add-item','text':expected}))

    def test_ambiguous_and_conditional_additions_defer(self):
        for prompt in ['Do not add an item "alpha".', 'Ask me before adding a task "alpha".',
                'Add an item "alpha" and "beta" to the list.', 'Add an item "alpha" and one item "beta".',
                'Add an item "alpha" then append "beta".', 'Add a task "alpha" if the build passes.',
                'Add an item "- [ ] literal marker".', 'Add an item " spaced ".',
                'Add an item "alpha"suffix.', 'Example: Add a task "alpha".']:
            self.assertIsNone(list_text(prompt),prompt)

    def test_cross_host_item_parity_and_unchanged_typed_guard(self):
        values=['alpha','verify local snapshot','a "quoted" value','更新 😀','if needed']
        cases=[]
        for verb in ['Add an item','Insert a task','Append an unchecked task']:
            for text in values:
                prompt='In notes.md, '+verb+' '+json.dumps(text)+' under "Tasks". Preserve the body.'
                for candidate in [text,text.upper(),'- [ ] '+text]:cases.append({'prompt':prompt,'args':{'action':'add-item','text':candidate}})
        script="""import {listText,listMismatch} from './plugins/pi/extension/intent-values.ts';
let input='';for await(const part of process.stdin)input+=part;
console.log(JSON.stringify(JSON.parse(input).map(c=>{const value=listText(c.prompt);return {value:value??null,blocked:!!listMismatch(value,c.args)};})));"""
        run=subprocess.run(['node','--experimental-strip-types','--input-type=module','-e',script],input=json.dumps(cases),
            cwd=Path(__file__).resolve().parents[1],text=True,capture_output=True,check=True)
        expected=[{'value':list_text(c['prompt']),'blocked':bool(list_mismatch(list_text(c['prompt']),c['args']))} for c in cases]
        self.assertEqual(json.loads(run.stdout),expected)
        self.assertTrue(all(c['value'] is not None for c in expected))
        prompt='Set frontmatter key title (string "alpha").'
        for value in ['alpha','"alpha"',True,None]:
            args={'action':'set','key':'title','value':value}
            self.assertEqual(typed_assignments(prompt),previous_typed(prompt))
            self.assertEqual(mismatch(typed_assignments(prompt),args),previous_mismatch(previous_typed(prompt),args))


if __name__=='__main__':unittest.main()
