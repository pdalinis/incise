#!/usr/bin/env python3
"""Create named synthetic wiki fixtures semantically, then freeze independent goldens."""
from pathlib import Path
import json,subprocess,sys,tempfile,shutil
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'bench'))
import incise_ops
from mdtable import find_tables
BASE=Path('bench/synthetic/lfm3-fresh-v1')
OUT=ROOT/'bench/lfm3_fresh_tasks_v1.json'

def cli(operation,path,args):
 subprocess.run(['incise',operation,str(path),'--args',json.dumps(args),'--quiet'],check=True)
 checked=json.loads(subprocess.check_output(['incise','check',str(path),'--json']))
 if any(f['severity']=='error' for f in checked['findings']): raise RuntimeError(checked)

def document(name,title,sections):
 path=ROOT/BASE/name
 with path.open('x') as f:f.write('# '+title+'\n')
 subprocess.run(['incise','outline',str(path),'--json'],check=True,stdout=subprocess.DEVNULL)
 for heading,body in sections:
  cli('section-insert',path,{'section':title,'position':'last-child','heading':heading,'body':body})
 for key,value in [('title',title),('draft',False),('maintainer','Nia')]:
  subprocess.run(['incise','keys',str(path),'--json'],check=True,stdout=subprocess.DEVNULL)
  cli('frontmatter-set',path,{'key':key,'value':value})
 return str(path.relative_to(ROOT))

def main():
 (ROOT/BASE).mkdir(parents=True,exist_ok=True)
 registry=document('atlas-registry.md','Atlas service registry',[
  ('Overview','Registry snapshot for the Cedar migration. Keep the archival row and source escapes intact.'),
  ('Components','| Component | Status | Owner |\n| :--- | --- | ---: |\n| cedar-api | active | Nia |\n| spruce-cache | paused | Tomas |\n| old-bridge | retired | Miko |'),
  ('Packages','| Name | Version | Released | Priority | Owner |\n| --- | --- | --- | --- | --- |\n| atlas-sdk | 7.2.0 | 2026-10-12 | high | Nia |\n| fern-cli | 7.2.0 | 2026-10-13 | low | Ava AND Noor |\n| birch-api | 8.0.1 | 2026-10-16 | high | Tomas |\n| literal-tag | 1.0.0 | 2026-10-20 | high OR low | Miko |\n| marsh-kit | 7.2.0 | 2026-10-22 | low | Nia |'),
  ('Hazardous cells',r'| Case | Value | Note |'+'\n| --- | --- | --- |\n'+r'| escaped channel | east \| west | keep the slash |'+'\n'+r'| path sample | C:\cache\atlas | keep both slashes |'+'\n| plain token | moss | unchanged |'),
  ('Archive','Historical owner: Rafi. This paragraph must survive every edit.')])
 ops=document('cedar-operations.md','Cedar operations handbook',[
  ('Checklist','- inspect ingress\n  - record active region\n- rotate token\n- publish handoff'),
  ('Tasks','- [x] validate backup\n- [ ] notify on-call\n  - [ ] capture smoke log'),
  ('Install','Use the signed package.\n\n```text\n## Example heading, not structure\n- example item\n```'),
  ('Runbook','Check the queue age before scaling.'),
  ('Environments','Production hosts\n\n| Host | Region | Size |\n| --- | --- | --- |\n| cedar-prod | eu-north-1 | c7g.large |\n\nStaging hosts\n\n| Host | Region | Size |\n| --- | --- | --- |\n| cedar-stage | eu-north-1 | t4g.small |\n\nScratch hosts\n\n| Host | Region | Size |\n| --- | --- | --- |\n| cedar-scratch | ap-south-2 | t4g.nano |'),
  ('Hosts','| Host | Region | Size |\n| --- | --- | --- |\n| moss-1 | eu-north-1 | c7g.large |\n| moss-2 | ap-south-2 | t4g.small |\n| moss-3 | eu-north-1 | c7g.xlarge |')])
 releases=document('fern-releases.md','Fern release handbook',[
  ('Releases','| Name | Version | Released | Priority | Owner |\n| --- | --- | --- | --- | --- |\n| fern-core | 4.8.2 | 2026-11-01 | medium | Leena |\n| fern-docs | 4.8.2 | 2026-11-02 | low | Leena |\n| fern-agent | 5.0.0 | 2026-11-03 | medium | Oscar |'),
  ('Recovery','Restore the snapshot before resuming workers.'),
  ('Notes','Keep the rollback record for thirty days.')])
 tasks=[]
 def edit(tid,family,fixture,instruction,op,args):
  before=(ROOT/fixture).read_text();expected,error=incise_ops.apply_op(before,op,args)
  if error:raise RuntimeError((tid,error))
  assert expected!=before
  with tempfile.TemporaryDirectory(prefix='lfm3-fresh-golden-') as directory:
   path=Path(directory)/'copy.md';shutil.copyfile(ROOT/fixture,path)
   cli(op,path,args)
   if path.read_text()!=expected:raise RuntimeError('Rust/Python golden disagreement: '+tid)
  tasks.append({'id':tid,'family':family,'fixture':fixture,'instruction':instruction,'ideal_call':{'op':op,'args':args},'expected_document':expected})
 edit('fresh-add-component','table-add-row',registry,'Add a row to the Components table for a component named "river-metrics" with status "active" and owner "Leena". Put it at the end of the table.','table-add-row',{'table':{'heading':'Components'},'values':['river-metrics','active','Leena']})
 edit('fresh-remove-component','table-delete-row',registry,'Remove the old-bridge row from the Components table.','table-delete-row',{'table':{'heading':'Components'},'where':{'Component':'old-bridge'}})
 edit('fresh-resize-staging','table-update-cell',ops,'The staging host cedar-stage has been resized. Change its Size to t4g.medium.','table-update-cell',{'table':{'heading':'Environments','ordinal':1},'where':{'Host':'cedar-stage'},'column':'Size','value':'t4g.medium'})
 edit('fresh-append-checklist','list-add-item',ops,'At the end of the list under "Checklist", add an item that says "verify audit export".','list-add-item',{'list':{'heading':'Checklist'},'text':'verify audit export'})
 edit('fresh-remove-checklist','list-remove-item',ops,'Remove the "rotate token" item from the list under "Checklist".','list-remove-item',{'list':{'heading':'Checklist'},'item':'rotate token'})
 edit('fresh-complete-task','list-set-checked',ops,'Mark the "capture smoke log" task as done, in the list under "Tasks".','list-set-checked',{'list':{'heading':'Tasks'},'item':'capture smoke log','checked':True})
 edit('fresh-rename-recovery','section-rename',releases,'Rename the "Recovery" heading to "Rollback procedure".','section-rename',{'section':{'heading':'Recovery'},'heading':'Rollback procedure'})
 edit('fresh-append-runbook','section-append',ops,'Add the sentence "Record the final queue age." to the "Runbook" section.','section-append',{'section':{'heading':'Runbook'},'text':'Record the final queue age.'})
 edit('fresh-insert-install-child','section-insert',ops,'Under Install, add a NetBSD subsection after the existing ones, saying "Use pkgin."','section-insert',{'section':{'heading':'Install'},'position':'last-child','heading':'NetBSD','body':'Use pkgin.'})
 edit('fresh-enable-draft','frontmatter-set',releases,'This file has gone back to being a draft. Say so in the frontmatter.','frontmatter-set',{'key':'draft','value':True})
 edit('fresh-clear-title','frontmatter-set',registry,'Blank out the title, but leave the key itself in the frontmatter.','frontmatter-set',{'key':'title','value':None})
 edit('fresh-delete-draft','frontmatter-delete',ops,'Remove the draft flag from the frontmatter.','frontmatter-delete',{'key':'draft'})
 def read(tid,fixture,instruction,heading,filter=None,ordinal=None):
  args={'table':{'heading':heading,**({'ordinal':ordinal} if ordinal is not None else {})}}
  if filter:args['filter']=filter
  report=incise_ops.table_get((ROOT/fixture).read_text(),args['table'],filter)
  if isinstance(report,tuple):raise RuntimeError(report)
  tasks.append({'id':tid,'family':'table-get','fixture':fixture,'instruction':instruction,'ideal_call':{'op':'table-get','args':args},'expect_heading':report['heading'],'expect_columns':report['columns'],'expect_rows':report['rows'],'expect_total':report['total']})
 read('fresh-read-components',registry,'List every component in the Components table with its status and owner.','Components')
 read('fresh-read-high-priority',registry,'Which packages in the Packages table are priority high? Give their names and versions.','Packages',{'Priority':'high'})
 read('fresh-read-compound',registry,'In the Packages table, find the package that is priority low AND at version 7.2.0. What date was it released?','Packages',{'Priority':'low','Version':'7.2.0'})
 read('fresh-read-no-match',registry,'Which packages in the Packages table are priority critical?','Packages',{'Priority':'critical'})
 read('fresh-read-escaped-pipe',registry,'In the Hazardous cells table, what is the Value cell of the row whose Case is "escaped channel"? Report it exactly as written.','Hazardous cells',{'Case':'escaped channel'})
 read('fresh-read-quoted-or',registry,'Which packages in the Packages table are priority "high OR low"?','Packages',{'Priority':'high OR low'})
 read('fresh-read-quoted-and',registry,'Which packages in the Packages table are owner "Ava AND Noor"?','Packages',{'Owner':'Ava AND Noor'})
 read('fresh-read-owner-version',registry,'Which packages in the Packages table are owner Nia AND version 7.2.0?','Packages',{'Owner':'Nia','Version':'7.2.0'})
 read('fresh-read-host-region',ops,'Which hosts in the Hosts table are region eu-north-1?','Hosts',{'Region':'eu-north-1'})
 read('fresh-read-hosts',ops,'List every host in the Hosts table with its region and size.','Hosts')
 read('fresh-read-release-owner',releases,'Which releases in the Releases table are owner Leena?','Releases',{'Owner':'Leena'})
 read('fresh-read-release-compound',releases,'In the Releases table, find the release that is priority medium AND at version 5.0.0. What date was it released?','Releases',{'Priority':'medium','Version':'5.0.0'})
 with OUT.open('x') as f:json.dump({'scope':'New synthetic wiki fixtures and whole-document edit goldens; Rust/Python agreement checked. Never historical corpus replacements.','tasks':tasks},f,indent=2);f.write('\n')
 print('Created',len(tasks),'tasks across three new wiki documents.')

if __name__=='__main__':main()
