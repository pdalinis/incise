"""Keep both hosts' workflow classifier decisions aligned on shared inputs."""
import json
from pathlib import Path
import random
import subprocess
import unittest
from sensenova_test_plugin_v1 import load_helper

generic_change=load_helper('markdown_guard').generic_change


class GuardParityTests(unittest.TestCase):
    def test_shared_structural_and_prose_edits(self):
        rng=random.Random(20261201)
        documents=[
            '# Note\n\nOld paragraph.\n',
            '---\nversion: old\n---\n\n# Note\n',
            '| Name | State |\n| --- | --- |\n| a\\|b | old |\n',
            '# Note\n\n- [ ] old task\n  - nested old item\n',
            '# Note\n\n```md\n# old example\n```\n',
            'Note\n====\n\nold paragraph\n',
            '# A\n\nold paragraph\n\n# B\n\nOther.\n',
            'old | prose operator\n',
        ]
        cases=[]
        for _ in range(400):
            before=rng.choice(documents)
            if rng.choice([True,False]):before=before.replace('\n','\r\n')
            if rng.randrange(4)==0:before='\ufeff'+before
            old=rng.choice(['old','Note','[ ]','absent',before])
            new=rng.choice(['new','更新','😀','new\n\nAdded.','new\n- item',''])
            tool=rng.choice(['patch','edit','write','write_file'])
            args={'path':rng.choice(['note.md','note.MARKDOWN','script.py'])}
            if tool=='patch':args.update(old_string=old,new_string=new)
            elif tool=='edit':args['edits']=[{'oldText':old,'newText':new}]
            else:args['content']=before.replace('old',new)
            cases.append({'tool':tool,'args':args,'before':before,'exists':True,'hint':rng.choice([None,None,'table','section'])})
        root=Path(__file__).resolve().parents[1]
        script='''import { genericChange } from './plugins/pi/extension/markdown-guard.ts';
let input='';for await (const part of process.stdin) input+=part;
console.log(JSON.stringify(JSON.parse(input).map(c=>genericChange(c.tool,c.args,c.before,c.exists,c.hint)??null)));'''
        result=subprocess.run(['node','--experimental-strip-types','--input-type=module','-e',script],
            cwd=root,input=json.dumps(cases),text=True,capture_output=True,check=True)
        actual=json.loads(result.stdout)
        expected=[generic_change(c['tool'],c['args'],c['before'],c['exists'],c['hint']) for c in cases]
        for i,(left,right) in enumerate(zip(actual,expected)):
            self.assertEqual(left,right,f'case {i}: {cases[i]}')
        self.assertEqual(len(actual),len(expected))


if __name__=='__main__':unittest.main()
