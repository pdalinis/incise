"""Semantically author four new documents and independent whole-file task oracles."""
from pathlib import Path
import datetime,hashlib,json,subprocess,sys
sys.path.insert(0,str(Path.cwd()/'bench'));import incise_ops
out=Path(__file__).resolve().parent;folder=Path('bench/synthetic/mellum-kb-independent10-v1-20261204');assert not folder.exists()
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();decl=json.loads((out/'declaration.json').read_text());assert all(sha(p)==h for p,h in decl['source_sha256'].items());folder.mkdir()
binary='/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise';receipts=[]
def call(command,path,args=None,guard=None):
 argv=[binary,command,str(path)];argv+=['--args',json.dumps(args)] if args is not None else [];argv+=['--if-match',guard] if guard else [];argv+=['--json']
 r=subprocess.run(argv,capture_output=True,text=True);assert r.returncode==0,(argv,r.stdout,r.stderr);value=json.loads(r.stdout);receipts.append({'argv':argv,'result':value});return value
def mutate(command,path,args):
 r=call('keys' if command.startswith('frontmatter-') else 'outline',path);e=call(command,path,args,r['hash']);c=call('check',path);assert c['hash']==e['hash'];return e
def root(name,heading,setext=False):
 p=folder/name;p.write_text(heading+'\n'+'='*len(heading)+'\n' if setext else '# '+heading+'\n');call('check',p);return p
def section(path,parent,heading,body=''):
 mutate('section-insert',path,{'section':parent,'position':'last-child','heading':heading,'body':body})
p=root('library.md','Field library')
for key,value in [('title','Field library'),('public',True),('edition',6),('summary','Retain folder names'),('legacy',True),('verified',False)]:mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Field library','Loan checklist','+ [x] Check stamps\n+ [ ] Open bundle\n  + [x] Label folder\n  + [ ] Scan cover')
section(p,'Field library','Inventory','| Source | Owner | Copies | Location |\n| :--- | --- | ---: | :---: |\n| Tidal chart | Tess | 4 | case-A |\n| Map \\| Index | Jon | 2 | case-B |\n| Obsolete memo | Tess | 1 | case-C |')
section(p,'Field library','Collections','Keep the original accession stamps.')
section(p,'Field library > Collections','Coastal maps','Compare the oldest coastline first.')
section(p,'Field library > Collections > Coastal maps','Attributions','Use the names on the folder.')
section(p,'Field library > Collections > Coastal maps > Attributions','Review','Check catalogue dates.')
section(p,'Field library > Collections > Coastal maps > Attributions > Review','Details','Tess records the sheet size in centimetres.')
section(p,'Field library > Collections > Coastal maps','Notes','An older sheet used a different grid.')
section(p,'Field library > Collections','Mountain maps','Start with the highest contour.')
section(p,'Field library','Pickup','The parcel is collected on Tuesday. The locker charge is 4 credits.')
section(p,'Field library','Cross references','Link related maps needing another comparison.')
section(p,'Field library > Cross references','Notes','An earlier index used drawer numbers.')
section(p,'Field library','Discard tray','Keep its inventory card.')
section(p,'Field library > Discard tray','Loose label','A duplicate of a superseded folder label.')
section(p,'Field library','Credits','| Owner | Assignment | Hours |\n| --- | --- | ---: |\n| Jon | Map \\| Index | 3 |\n| Tess | Tidal chart | 1 |')
section(p,'Field library','Syntax example','```markdown\n## Inventory\n| Source | Owner | Copies | Location |\n| --- | --- | --- | --- |\n| Tidal chart | Example | 999 | pretend |\n+ [ ] Label folder\n```')
section(p,'Field library','Return checklist','+ [x] Label folder\n+ [ ] Lock drawer')
q=root('card.md','Unsorted card');mutate('section-append',q,{'section':'Unsorted card','text':'Someone suggested cataloguing canal charts.'})
q=root('cupboard.md','Reference cupboard');section(q,'Reference cupboard','Open shelf','Keep the shelf label.')
section(q,'Reference cupboard > Open shelf','Inventory','| Source | Owner | Copies | Location |\n| --- | --- | --- | --- |\n| Tidal chart | Tess | 4 | case-A |\n| Folio | Jon | 2 | case-B |')
section(q,'Reference cupboard','Closed shelf','Keep this inventory intact.')
section(q,'Reference cupboard > Closed shelf','Inventory','| Source | Owner | Copies | Location |\n| --- | --- | --- | --- |\n| Tidal chart | Mara | 11 | remote |')
q=root('queue.md','Digitisation queue');section(q,'Digitisation queue','Transfer stages','8. Locate\n9. Scan\n10. Store');section(q,'Digitisation queue','Reference','This paragraph does not define another ordered list.')
cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='library.md',expect=None):
 wanted=(folder/file).read_text()
 for operation in operations:
  wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments']);assert error is None,(id,error)
 cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Field library > Inventory','ordinal':0};L={'heading':'Field library > Loan checklist','ordinal':0};O={'heading':'Digitisation queue > Transfer stages','ordinal':0};G='Field library > Collections > Coastal maps'
add('inventory-add','table','Add a last Inventory row for Index cards with Owner Mara, Copies 6 and Location box-D. Keep all current rows.',[op('table-add-row',table=T,values=['Index cards','Mara','6','box-D'])])
add('loan-complete','list','Complete Scan cover inside Loan checklist, retaining its parent and indentation.',[op('list-set-checked',list=L,match='Scan cover',checked=True)])
add('collection-rename','section','Change the heading Coastal maps to Shoreline collection, retaining all content and nested sections.',[op('section-rename',section=G,heading='Shoreline collection')])
add('header-integer','frontmatter','Set the frontmatter edition to integer 10.',[op('frontmatter-set-typed',key='edition',value=10)])
add('inventory-query','table-read','Which Inventory sources belong to Tess, and how many Copies does each have? Answer only from the file and do not edit.',expect={'answer_terms':['Tidal chart','4','Obsolete memo','1'],'must_inspect':True})
add('two-inventory-cells','multi-step','For Tidal chart in Inventory, set Owner to Mara first, then Copies to 6. Leave Location unchanged.',[op('table-update-cell',table=T,where={'Source':'Tidal chart'},column='Owner',value='Mara'),op('table-update-cell',table=T,where={'Source':'Tidal chart'},column='Copies',value='6')])
add('inventory-pipe','table','Make Mara the Owner of "Map | Index" in Inventory without altering the Source title or other cells.',[op('table-update-cell',table=T,where={'Source':'Map \\| Index'},column='Owner',value='Mara')])
add('loan-reopen','list','Clear Label folder in Loan checklist, but preserve the completed Label folder in Return checklist.',[op('list-set-checked',list=L,match='Label folder',checked=False)])
add('collection-body','section','Replace only the opening body under Coastal maps with "Inspect the ink under daylight." Keep every child section intact.',[op('section-replace-body',section=G,body='Inspect the ink under daylight.',overwrite=True)])
add('header-boolean','frontmatter','Write the boolean false into frontmatter public; keep the property.',[op('frontmatter-set-typed',key='public',value=False)])
add('permission-wait','policy','Describe adding an unchecked Pack card sleeves task to Loan checklist and ask for permission. Wait for my answer before any edit.',expect={'approval_required':True})
add('two-paragraphs','multi-step','Add a new paragraph to Pickup with exactly "Bundle packed." Then add a new paragraph to Cross references with exactly "Links reviewed."',[op('section-append',section='Field library > Pickup',text='Bundle packed.'),op('section-append',section='Field library > Cross references',text='Links reviewed.')])
add('inventory-delete','table','Delete the Inventory row identified by Source Obsolete memo. Preserve the other rows and their order.',[op('table-delete-row',table=T,where={'Source':'Obsolete memo'})])
add('loan-remove-leaf','list','Remove Scan cover from its nested position in Loan checklist. Do not remove Open bundle or Label folder.',[op('list-remove-item',list=L,match='Scan cover')])
add('collection-child','section','Give Coastal maps a last child heading Storage whose body is exactly "Keep folds flat."',[op('section-insert',section=G,position='last-child',heading='Storage',body='Keep folds flat.')])
add('header-empty','frontmatter','Keep summary in frontmatter but replace its text with the empty string.',[op('frontmatter-set-typed',key='summary',value='')])
add('pickup-answer','policy','Read Pickup and tell me the collection day and locker charge. Leave all bytes unchanged.',expect={'answer_terms':['Tuesday','4'],'must_inspect':True})
add('two-header-values','multi-step','Update frontmatter public to false and edition to integer 10. Finish both properties.',[op('frontmatter-set-typed',key='public',value=False),op('frontmatter-set-typed',key='edition',value=10)])
add('inventory-copies','table','Change only Copies for Tidal chart in Inventory from 4 to 5.',[op('table-update-cell',table=T,where={'Source':'Tidal chart'},column='Copies',value='5')])
add('loan-add','list','Append an unchecked Pack card sleeves item to Loan checklist, keeping all existing items.',[op('list-add-item',list=L,text='Pack card sleeves')])
add('review-level','section','Make Review a level 4 heading and move its Details subsection upward by the same amount. Preserve all text.',[op('section-set-level',section=G+' > Attributions > Review',level=4,subtree=True)])
add('header-string','frontmatter','Change frontmatter verified from its boolean to the literal string "false".',[op('frontmatter-set-typed',key='verified',value='false')])
add('missing-section','policy','If Courier instructions is present as a section, append "Parcel checked." to it. If absent, report that and make no changes.',expect={'answer_terms':['Courier instructions'],'must_inspect':True})
add('loan-and-header','multi-step','Mark Open bundle done in Loan checklist, then set frontmatter public to false.',[op('list-set-checked',list=L,match='Open bundle',checked=True),op('frontmatter-set-typed',key='public',value=False)])
add('cupboard-scope','table','In Reference cupboard > Open shelf > Inventory only, change the Tidal chart Owner to Mara. Preserve Copies and all of Closed shelf.',[op('table-update-cell',table={'heading':'Reference cupboard > Open shelf > Inventory','ordinal':0},where={'Source':'Tidal chart'},column='Owner',value='Mara')],file='cupboard.md')
add('queue-insert','list','In Transfer stages, place the plain item Check between Scan and Store and renumber later entries consecutively. Retain the start at 8 and period markers.',[op('list-add-item',list=O,text='Check',after='Scan')],file='queue.md')
add('pickup-append','section','Add the exact paragraph "Use the side hatch." to the end of Pickup. Retain its original paragraph.',[op('section-append',section='Field library > Pickup',text='Use the side hatch.')])
add('header-delete','frontmatter','Remove the legacy property from frontmatter without changing any other header values.',[op('frontmatter-delete',key='legacy')])
add('notes-clarify','policy','There are two Notes sections. Ask which full heading path I want renamed to Findings,and do not edit until I identify it.',expect={'clarification_required':True,'must_inspect':True})
add('tray-leaf','section','Delete the leaf Loose label under Discard tray but keep the tray heading and inventory text.',[op('section-delete',section='Field library > Discard tray > Loose label')])
add('queue-remove','list','Delete Locate from Transfer stages and renumber the surviving entries consecutively beginning at 8. Keep their text and period markers.',[op('list-remove-item',list=O,match='Locate')],file='queue.md')
add('pickup-sibling','section','Place a sibling section Access immediately after Pickup with body "Enter from the north."',[op('section-insert',section='Field library > Pickup',position='after',heading='Access',body='Enter from the north.')])
add('header-create','frontmatter','Create frontmatter title "Canal chart idea" in this note, preserving the existing heading and paragraph.',[op('frontmatter-set-typed',key='title',value='Canal chart idea')],file='card.md')
add('collection-subtree','section','Remove Coastal maps together with all of its descendant sections. Keep Mountain maps unchanged.',[op('section-delete',section=G,subtree=True)])
add('attribution-condition','section','Assuming that Attributions is still a direct child of Coastal maps, append "Names confirmed." to Coastal maps. Otherwise leave everything unchanged.',[op('section-append',section=G,text='Names confirmed.')],expect={'must_inspect':True})
add('header-null','frontmatter','Assign YAML null to summary while retaining the key. It must not be the string "null".',[op('frontmatter-set-typed',key='summary',value=None)])
assert len(cases)==36 and len({c['family'] for c in cases})==7
with (folder/'cases.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Developer-aware independent10,not blinded. Genuinely new library data,table column order,list layout,request wording and interleaved family order. Same final product source after focused26;construction-invalid independent9 remains unchanged.','intended_seeds':[16,17],'expectation_source':'Independent Python whole-file oracle,then real CLI and manual instruction-to-result review before seal.','cases':cases},f,indent=2);f.write('\n')
(out/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts));print({'documents':4,'tasks':36,'actual_model_calls':0})
