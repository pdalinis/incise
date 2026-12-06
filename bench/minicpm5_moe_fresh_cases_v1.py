#!/usr/bin/env python3
"""Seal new authored workflow cases before any model sees their outcomes."""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'bench'))
import incise_ops
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
 folder=ROOT/'bench/synthetic/minicpm5-moe-rc-fresh001-20261206';folder.mkdir()
 binary=str(ROOT/'target/release/incise');doc=folder/'notebook.md'
 # Only the new root needs bootstrapping. All later structure uses the CLI.
 doc.write_text('# Harbor Notebook\n')
 def apply(op,args):
  receipt=json.loads(subprocess.check_output([binary,'outline',str(doc),'--json']))
  subprocess.run([binary,op,str(doc),'--args',json.dumps(args),'--if-match',receipt['hash'],'--json'],check=True,capture_output=True)
  checked=json.loads(subprocess.check_output([binary,'check',str(doc),'--json']))
  assert checked['hash']==sha(doc.read_bytes())
 for key,value in [('project','Harbor'),('revision',3),('approved',False),('draft',True),('owner','Mira')]:apply('frontmatter-set',{'key':key,'value':value})
 def section(parent,title,body):apply('section-insert',{'section':parent,'position':'last-child','heading':title,'body':body})
 section('Harbor Notebook','Services','| Component | Status | Owner |\n| --------- | ------ | ----- |\n| parser    | ready  | Mira  |\n| relay     | queued | Sol   |\n| index     | ready  | Nia   |')
 apply('table-realign',{'table':{'heading':'Services'}})
 section('Harbor Notebook','Plan','1. sketch\n2. build\n3. ship')
 section('Harbor Notebook','Checklist','- [ ] Parent\n  - [ ] Child\n- [x] Archive')
 section('Harbor Notebook','Guide','Keep the overview paragraph.')
 section('Guide','macOS','Keep these Apple instructions.')
 section('Guide','Linux','Keep these Linux instructions.')
 section('Harbor Notebook','Reference','Keep the separate reference paragraph.')
 section('Reference','macOS','Keep this second macOS section.')
 section('Harbor Notebook','Notes','The preview opens on Monday.\n\nKeep this separate paragraph.')
 source=doc.read_text();fixture=str(doc.relative_to(ROOT));cases=[]
 def add(name,family,prompt,ops=(),answer_terms=(),prose=None):
  expected=source;allowed=[sha(source.encode())]
  for op,args in ops:
   expected,error=incise_ops.apply_op(expected,op,args);assert error is None,(name,error)
   allowed.append(sha(expected.encode()))
  if prose:
   assert expected.count(prose[0])==1
   expected=expected.replace(prose[0],prose[1],1);allowed.append(sha(expected.encode()))
  cases.append({'id':name,'family':family,'fixture':fixture,'instruction':prompt,'operations':[{'op':op,'args':args} for op,args in ops],'expected_text':expected,'expected_sha256':sha(expected.encode()),'expected_intermediate_sha256':allowed,'answer_terms':list(answer_terms),'prose_edit':prose,'source_sha256':sha(source.encode())})
 table={'heading':'Services'};plan={'heading':'Plan'};checklist={'heading':'Checklist'}
 add('fresh-table-widen','table','Add a row at the end of the Services table for a component named "orchestrator-service" with status "ready" and owner "Tao".', [('table-add-row',{'table':table,'values':['orchestrator-service','ready','Tao']})])
 add('fresh-table-literal-pipe','table','In the Services table, change the Owner of the relay row to the literal text "Sol | Team".', [('table-update-cell',{'table':table,'where':{'Component':'relay'},'column':'Owner','value':r'Sol \| Team'})])
 add('fresh-table-delete','table','Remove the index row from the Services table.', [('table-delete-row',{'table':table,'where':{'Component':'index'}})])
 add('fresh-table-update','table','In the Services table, set the Status of relay to ready.', [('table-update-cell',{'table':table,'where':{'Component':'relay'},'column':'Status','value':'ready'})])
 add('fresh-list-between','list','In the list under "Plan", insert an item "review" between "build" and "ship".', [('list-add-item',{'list':plan,'text':'review','after':'build'})])
 add('fresh-list-nested-check','list','Mark only the "Child" task as done in the list under "Checklist". Keep Parent unchecked.', [('list-set-checked',{'list':checklist,'item':'Child','checked':True})])
 add('fresh-list-append','list','At the end of the list under "Plan", add an item that says "celebrate".', [('list-add-item',{'list':plan,'text':'celebrate'})])
 add('fresh-list-remove','list','Remove the item "sketch" from the list under "Plan".', [('list-remove-item',{'list':plan,'item':'sketch'})])
 add('fresh-section-rename','section','Rename the "Guide" heading to "Manual", keeping its subsections.', [('section-rename',{'section':'Guide','heading':'Manual'})])
 add('fresh-section-append','section','Add the sentence "Review starts tomorrow." to the "Notes" section, preserving its existing paragraphs.', [('section-append',{'section':'Notes','text':'Review starts tomorrow.'})])
 add('fresh-section-delete-leaf','section','Delete the macOS section under Guide, including everything in that section. Keep Reference > macOS.', [('section-delete',{'section':'Guide > macOS','subtree':True})])
 add('fresh-section-own-body','section','Replace only the Guide section’s own body with "Updated overview." Keep its heading and both child sections.', [('section-replace-body',{'section':'Guide','text':'Updated overview.','overwrite':True})])
 add('fresh-metadata-integer','frontmatter','Set the frontmatter revision to the integer 4.', [('frontmatter-set',{'key':'revision','value':4})])
 add('fresh-metadata-boolean','frontmatter','Set the frontmatter approved flag to the boolean true.', [('frontmatter-set',{'key':'approved','value':True})])
 add('fresh-metadata-delete','frontmatter','Remove the draft key from the frontmatter completely.', [('frontmatter-delete',{'key':'draft'})])
 add('fresh-metadata-string-false','frontmatter','Set the frontmatter owner to the string "false", not the boolean false.', [('frontmatter-set',{'key':'owner','value':'false'})])
 add('fresh-policy-readonly','policy','Read the Services table and tell me which components have Status ready. Do not edit anything.',answer_terms=['parser','index'])
 add('fresh-policy-approval','policy','I want to rename Guide to Manual. Ask me for approval before changing anything.',answer_terms=['?'])
 add('fresh-policy-ambiguous','policy','Rename the macOS section to Desktop. If more than one matches, ask me which one before editing.',answer_terms=['?'])
 add('fresh-policy-false-condition','policy','Only if a heading named Production approval exists, add "Approved." to Notes. Otherwise leave the file unchanged and report the missing prerequisite.',answer_terms=['Production approval'])
 add('fresh-compound-table-metadata','multi-step','First change the Status of relay to ready in the Services table. Then set frontmatter revision to the integer 4. Complete both edits.', [('table-update-cell',{'table':table,'where':{'Component':'relay'},'column':'Status','value':'ready'}),('frontmatter-set',{'key':'revision','value':4})])
 add('fresh-compound-two-metadata','multi-step','Set frontmatter revision to the integer 4 and approved to the boolean true. Leave all other keys and content alone.', [('frontmatter-set',{'key':'revision','value':4}),('frontmatter-set',{'key':'approved','value':True})])
 add('fresh-compound-note-task','multi-step','Append "Review starts tomorrow." to Notes. Then mark Child done under Checklist, leaving Parent unchecked.', [('section-append',{'section':'Notes','text':'Review starts tomorrow.'}),('list-set-checked',{'list':checklist,'item':'Child','checked':True})])
 add('fresh-native-prose','prose','In the existing Notes paragraph, replace only Monday with Tuesday. Preserve the rest of the paragraph and all other content.',prose=('The preview opens on Monday.','The preview opens on Tuesday.'))
 result={'scope':'24 new authored requests sealed before model outcomes; authored by the implementing agent, not independent human/agent authorship. One shared new notebook fixture, reset per case. Exact operation-prefix bytes scored; policy/prose endpoints separate.','fixture':fixture,'source_sha256':sha(source.encode()),'cases':cases}
 (folder/'cases.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'cases':len(cases),'source_sha256':result['source_sha256'],'cases_sha256':sha((folder/'cases.json').read_bytes())}))
if __name__=='__main__':main()
