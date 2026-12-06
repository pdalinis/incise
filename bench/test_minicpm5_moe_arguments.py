"""MiniCPM-specific frontend encodings; independent of the core edit oracle."""
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('hermes_plugin_checks',ROOT/'plugins/hermes/test_plugin.py')
checks=importlib.util.module_from_spec(spec);spec.loader.exec_module(checks)
adapter=checks.plugin.safe_routed

for value,expected in [('a|b',r'a\|b'),(r'a\|b',r'a\|b'),(r'a\\|b',r'a\\\|b'),('plain','plain')]:
 original={'action':'update-cell','value':value}
 assert adapter.minicpm5_arguments('table_edit',original)['value']==expected
 assert original['value']==value
assert adapter.minicpm5_arguments('table_edit',{'action':'add-row','values':['a|b',0]})['values']==[r'a\|b',0]
assert adapter.minicpm5_arguments('table_edit',{'action':'add-row','values':{'Name':'a|b'}})['values']=={'Name':r'a\|b'}
assert adapter.minicpm5_routing_prompt('Mark only the "Calibrate" task as done in the list under "Lab".')=='Mark the "Calibrate" task as done, in the list under "Lab".'
assert adapter.minicpm5_routing_prompt('In `notes.md`: Under Guide, add a Solaris subsection saying "Use ports."') == 'In `notes.md`, Under Guide, add a Solaris subsection saying "Use ports."'
assert adapter.minicpm5_routing_prompt('In `notes.md`: Read Services and tell me the components whose Status is ready. Do not edit anything.') == 'In `notes.md`, Read the Services table and tell me the components whose Status is ready. Do not edit anything.'
assert adapter.minicpm5_routing_prompt('Add the sentence "Plan soon." to the "Summary" section, preserving its existing paragraphs.') == 'Add the sentence "Plan soon." to the "Summary" section.'
for prompt in ['Append "Read Services and tell me the names" to Notes.', 'Set frontmatter description to the string "frontmatter enabled flag to the boolean true".', 'Append "task as done in the list under Lab" to Notes.']:
 assert adapter.minicpm5_routing_prompt(prompt)==prompt
assert adapter.minicpm5_first_family('First change the table. Then set frontmatter count to the integer 7.') == 'table'
assert adapter.minicpm5_first_family('Append "A sentence. Then some data." to Notes. Then mark Child done under Checklist.') == 'section'
assert adapter.minicpm5_first_family('Append "A sentence. Then some data." to Notes.') is None
assert adapter.minicpm5_structural_only('Append "Review soon." to Notes. Then mark Child done under Checklist.')
assert adapter.minicpm5_assignments('Set the frontmatter approved flag to the boolean true.') == {'approved': True}
assert adapter.minicpm5_assignments('Set frontmatter release to the string "false", and revision to the integer 8; then enabled to the boolean false.') == {'release': 'false', 'revision': 8, 'enabled': False}
assert adapter.minicpm5_assignments('Append "Set frontmatter draft to the boolean true." to Notes.') == {}
assert adapter.minicpm5_assignments('Set frontmatter revision to the integer 8, then revision to the integer 9.') == {}
assert adapter.minicpm5_assignments('Set frontmatter value to the integer 9007199254740992.') == {}
for kind,literal,value,expected in [('integer','7','7',7),('boolean','false','false',False),('null','null','null',None),('string','"7"',7,'7')]:
 original={'action':'set','key':'count','value':value}
 adjusted=adapter.minicpm5_arguments('frontmatter_edit',original,f'Set frontmatter count to the {kind} {literal}.')
 assert type(adjusted['value']) is type(expected) and adjusted['value']==expected
 assert original['value']==value
assert adapter.minicpm5_arguments('frontmatter_edit',{'action':'set','key':'count','value':'8'},'Set frontmatter count to the integer 7.')['value']=='8'
assert adapter.minicpm5_prose_only('In `notes.md`: In the existing Summary paragraph, replace only cold with warm, preserving everything else.')
assert not adapter.minicpm5_prose_only('Replace the whole Summary body with "warm".')
assert adapter.minicpm5_insert_refusal('Under Guide, add a Solaris subsection after the existing ones.', {'new_heading':'Solaris','position':'after'})
assert not adapter.minicpm5_insert_refusal('Under Guide, add a Solaris subsection after the existing ones.', {'new_heading':'Solaris','position':'last-child'})
print('MiniCPM5 Hermes frontend encodings passed')
