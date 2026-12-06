"""MiniCPM-specific frontend encodings; independent of the core edit oracle."""
import importlib.util
import hashlib
import os
from pathlib import Path
from unittest.mock import patch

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
delete_prompt='In `notes.md`: Delete the Solaris section under Setup, including everything in that section. Keep Upgrade > Solaris.'
assert adapter.minicpm5_delete(delete_prompt)=={'target':'Setup > Solaris','preserve':'Upgrade > Solaris'}
assert adapter.minicpm5_delete(delete_prompt+' Then change another file.') is None
assert adapter.minicpm5_delete_refusal(delete_prompt,'section_edit',{'action':'delete','section':{'heading':'Setup'},'subtree':True})
assert adapter.minicpm5_delete_refusal(delete_prompt,'section_edit',{'action':'delete','section':{'heading':'Setup > Solaris','ordinal':1},'subtree':True})
assert adapter.minicpm5_delete_refusal(delete_prompt,'terminal',{'command':'remove-file'})
assert not adapter.minicpm5_delete_refusal(delete_prompt,'section_edit',{'action':'delete','section':{'heading':'Notebook > Setup > Solaris'},'subtree':True})
entries=[adapter.OutlineEntry(path=path,heading=path.split(' > ')[-1]) for path in ['Notebook','Notebook > Setup','Notebook > Setup > Solaris','Notebook > Upgrade','Notebook > Upgrade > Solaris']]
with patch.object(adapter.safety,'check_read',return_value=None), patch.object(adapter,'_run_read',return_value={'hash':'a'*64,'text':'unit outline'}), patch.object(adapter,'parse_outline',return_value=entries):
 spec=adapter.minicpm5_delete_route(delete_prompt,str(ROOT))
 assert spec.write and spec.operation=='section-delete' and spec.arguments({})=={'section':'Notebook > Setup > Solaris','subtree':True}
 assert adapter.minicpm5_delete_route(delete_prompt.replace('Upgrade > Solaris','Setup'),str(ROOT)) is None
 with patch.object(adapter,'parse_outline',return_value=entries+[entries[2]]):
  assert adapter.minicpm5_delete_route(delete_prompt,str(ROOT)) is None
 with patch.dict(os.environ,{'INCISE_MODEL_FAMILY':''}):
  host=adapter.SafeRoutedAdapter(requested_profile='auto',standard_tools=['section_edit'],serialize_write=checks.plugin._serialize_write,tool_error=checks.plugin.tool_error,tool_result=checks.plugin.tool_result)
  kw={'session_id':'scope','task_id':'task','turn_id':'turn','model':'MiniCPM5-15B-A2.5B'}
  host.pre_llm_call(user_message=delete_prompt.replace('Upgrade > Solaris','Setup'),**kw)
  state=host._states[host._key('scope','task')]
  assert state.spec is None and state.policy is not None
  assert host.pre_tool_call('section_edit',args={'action':'delete','section':{'heading':'Setup > Solaris'},'subtree':True},**kw)['action']=='block'
compound_prompt='In `release.md`: Append "Launch soon." to Logs. Then mark Deploy done under Shipping, leaving Review unchecked.'
assert adapter.minicpm5_append_checkbox(compound_prompt)=={'section':'Logs','text':'Launch soon.','list':'Shipping','item':'Deploy','preserve_item':'Review'}
assert adapter.minicpm5_append_checkbox(compound_prompt+' Then run tests.') is None
assert adapter.minicpm5_append_checkbox(compound_prompt.replace('"Launch soon."','"# A new heading"')) is None
outline=[adapter.OutlineEntry(path='Notebook > Logs',heading='Logs')]
lists=[adapter.ListEntry(heading='Notebook > Shipping',ordinal=0)]
items=[adapter.ListItem(text='Deploy',checked=False,depth=0,parent=None),adapter.ListItem(text='Review',checked=False,depth=0,parent=None)]
with patch.object(adapter.safety,'check_read',return_value=None), patch.object(adapter,'_run_read',return_value={'hash':'a'*64,'text':'unit reader'}), patch.object(adapter,'parse_outline',return_value=outline), patch.object(adapter,'parse_list_summary',return_value=lists), patch.object(adapter,'list_items',return_value=items):
 spec=adapter.minicpm5_append_checkbox_route(compound_prompt,str(ROOT))
 assert spec.write and spec.operation=='section-append' and spec.arguments({})=={'section':'Notebook > Logs','text':'Launch soon.'}
 assert spec.followups({})==[{'operation':'list-set-checked','arguments':{'list':{'heading':'Notebook > Shipping','ordinal':0},'match':'Deploy','checked':True}}]
 with patch.object(adapter,'list_items',return_value=[items[0],adapter.ListItem(text='Review',checked=True,depth=0,parent=None)]):
  assert adapter.minicpm5_append_checkbox_route(compound_prompt,str(ROOT)) is None
with patch.object(adapter.safety,'check_read',return_value=None), patch.dict(os.environ,{'INCISE_MODEL_FAMILY':''}):
 host=adapter.SafeRoutedAdapter(requested_profile='auto',standard_tools=['table_edit'],serialize_write=checks.plugin._serialize_write,tool_error=checks.plugin.tool_error,tool_result=checks.plugin.tool_result)
 kw={'session_id':'query','task_id':'task','turn_id':'turn','model':'MiniCPM5-15B-A2.5B'}
 host.pre_llm_call(user_message='Which packages are urgent?',**kw)
 state=host._states[host._key('query','task')]
 path=ROOT/'corpus/tables/ragged.md';digest=hashlib.sha256(path.read_bytes()).hexdigest()
 state.spec=adapter.RouteSpec('table-query',str(path),adapter._schema('table_query','Read the resolved query.'),'rows',False,lambda _params:{},'Read the actual query.')
 state.completed=True;state.prepared_reply_only=True
 state.minicpm5_read_receipt={'path':str(path),'hash':digest,'rows':{'columns':['Name'],'rows':[],'matched':0,'total':5},'query':{'filter':{'Priority':'urgent'}}}
 response=host.llm_request(request={'tools':[{'type':'function','function':{'name':'read_file','parameters':{}}}],'messages':[{'role':'system','content':'Original system'}]},**kw)['request']
 assert response['tools']==[] and 'Zero rows matched' in response['messages'][-1]['content']
print('MiniCPM5 Hermes frontend encodings passed')
