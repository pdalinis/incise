"""Semantically author four new documents and independent whole-file task oracles."""
from pathlib import Path
import datetime,hashlib,json,subprocess,sys
sys.path.insert(0,str(Path.cwd()/'bench'));import incise_ops
out=Path(__file__).resolve().parent;folder=Path('bench/synthetic/mellum-kb-independent9-v1-20261204');assert not folder.exists()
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
p=root('listening.md','Listening log',True)
for key,value in [('title','Listening log'),('active',True),('edition',7),('caption','Keep the original labels'),('obsolete',True),('reviewed',False)]:mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Listening log','Clips','| Clip | Minutes | Editor | Drawer |\n| :--- | ---: | --- | :---: |\n| Harbour sounds | 14 | Uma | west |\n| Morning \\| Evening | 8 | Zed | east |\n| Draft take | 3 | Uma | spare |')
section(p,'Listening log','Desk checks','* [ ] Open case\n  * [ ] Inspect adapter\n  * [x] Label reel\n* [x] Charge recorder')
section(p,'Listening log','Sessions','Keep the recording dates beside their source labels.')
section(p,'Listening log > Sessions','Harbour morning','Record gulls before the ferry arrives.')
section(p,'Listening log > Sessions > Harbour morning','Credits','Use the names printed on the sleeve.')
section(p,'Listening log > Sessions > Harbour morning > Credits','Recheck','Compare the dates on the log card.')
section(p,'Listening log > Sessions > Harbour morning > Credits > Recheck','Measurements','Uma records the duration in seconds.')
section(p,'Listening log > Sessions > Harbour morning','Notes','The first take used a different adapter.')
section(p,'Listening log > Sessions','Evening bells','Start beside the clock tower.')
section(p,'Listening log','Travel','Collect the loan case on Friday. The tram fare is 6 tokens.')
section(p,'Listening log','Index','Keep links to recordings needing another listen.')
section(p,'Listening log > Index','Notes','An earlier index used shelf numbers.')
section(p,'Listening log','Archive shelf','Keep the handwritten inventory card.')
section(p,'Listening log > Archive shelf','Scrap','A duplicate of a discarded label.')
section(p,'Listening log','Attribution','| Editor | Clip | Takes |\n| --- | --- | ---: |\n| Zed | Morning \\| Evening | 4 |\n| Uma | Harbour sounds | 2 |')
section(p,'Listening log','Markup sample','```markdown\n## Clips\n| Clip | Minutes | Editor | Drawer |\n| --- | --- | --- | --- |\n| Harbour sounds | 999 | Example | pretend |\n* [ ] Label reel\n```')
section(p,'Listening log','Return checks','* [x] Label reel\n* [ ] Close case')
q=root('capture.md','Pocket capture');mutate('section-append',q,{'section':'Pocket capture','text':'A visitor suggested recording the old tram bell.'})
q=root('cabinet.md','Cabinet register');section(q,'Cabinet register','Loan shelf','Preserve this shelf label.')
section(q,'Cabinet register > Loan shelf','Clips','| Clip | Minutes | Editor | Drawer |\n| --- | --- | --- | --- |\n| Harbour sounds | 14 | Uma | west |\n| Town clock | 5 | Zed | north |')
section(q,'Cabinet register','Backup shelf','Keep the backup inventory intact.')
section(q,'Cabinet register > Backup shelf','Clips','| Clip | Minutes | Editor | Drawer |\n| --- | --- | --- | --- |\n| Harbour sounds | 22 | Rin | remote |')
q=root('queue.md','Transfer queue');section(q,'Transfer queue','Copy order','3) Connect\n4) Capture\n5) Disconnect');section(q,'Transfer queue','Reference','Do not infer an item order from this paragraph.')
cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='listening.md',expect=None):
 wanted=(folder/file).read_text()
 for operation in operations:
  wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments']);assert error is None,(id,error)
 cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Listening log > Clips','ordinal':0};L={'heading':'Listening log > Desk checks','ordinal':0};O={'heading':'Transfer queue > Copy order','ordinal':0};G='Listening log > Sessions > Harbour morning'
add('clip-add','table','Extend Clips with a final row for Interview notes: Minutes 11, Editor Rin, Drawer lower-left. Keep the existing rows.',[op('table-add-row',table=T,values=['Interview notes','11','Rin','lower-left'])])
add('clip-duration','table','In Clips, the Minutes cell for Harbour sounds should read 16; keep its Editor and Drawer.',[op('table-update-cell',table=T,where={'Clip':'Harbour sounds'},column='Minutes',value='16')])
add('clip-pipe','table','In the Clips table, change only the Editor of "Morning | Evening" to Rin. Keep the complete clip title.',[op('table-update-cell',table=T,where={'Clip':'Morning \\| Evening'},column='Editor',value='Rin')])
add('clip-delete','table','Remove the Draft take entry from Clips, keeping the remaining entries in their existing order.',[op('table-delete-row',table=T,where={'Clip':'Draft take'})])
add('clip-query','table-read','Read Clips and list the Clip and Minutes values for entries whose Editor is Uma. Leave the file alone.',expect={'answer_terms':['Harbour sounds','14','Draft take','3'],'must_inspect':True})
add('desk-add','list','Add "Pack spare tape" as the final unchecked task in Desk checks.',[op('list-add-item',list=L,text='Pack spare tape')])
add('desk-complete','list','Mark the nested "Inspect adapter" task complete under Desk checks without moving it.',[op('list-set-checked',list=L,match='Inspect adapter',checked=True)])
add('desk-reopen','list','Reopen Label reel in Desk checks. Keep the separately listed Label reel in Return checks completed.',[op('list-set-checked',list=L,match='Label reel',checked=False)])
add('desk-leaf','list','Delete only the nested Inspect adapter task; keep its parent Open case and its sibling Label reel.',[op('list-remove-item',list=L,match='Inspect adapter')])
add('queue-insert','list','Between Capture and Disconnect in Copy order, insert the plain item Review. Renumber the later entries, preserving the initial 3) and parenthesis markers.',[op('list-add-item',list=O,text='Review',after='Capture')],file='queue.md')
add('queue-remove','list','Remove Connect from Copy order. Preserve the spelling and existing numbers of the surviving entries.',[op('list-remove-item',list=O,match='Connect')],file='queue.md')
add('session-rename','section','Please retitle Harbour morning as Waterfront dawn. Leave the body and every descendant untouched.',[op('section-rename',section=G,heading='Waterfront dawn')])
add('travel-append','section','Add a final paragraph to Travel containing exactly "Use the covered entrance." Keep its current paragraph.',[op('section-append',section='Listening log > Travel',text='Use the covered entrance.')])
add('session-child','section','Under Harbour morning, create a final child section called Storage with the text "Keep the reel dry."',[op('section-insert',section=G,position='last-child',heading='Storage',body='Keep the reel dry.')])
add('credits-level','section','Promote Credits by one heading level together with every subsection beneath it. Credits must end up at level 3; preserve all prose.',[op('section-set-level',section=G+' > Credits',level=3,subtree=True)])
add('session-delete-tree','section','Delete Harbour morning and its entire section tree. The separate Evening bells section must stay.',[op('section-delete',section=G,subtree=True)])
add('session-body','section','Set the introductory body of Harbour morning to "Record the ferry at 07:30." without changing any child section.',[op('section-replace-body',section=G,body='Record the ferry at 07:30.',overwrite=True)])
add('archive-scrap','section','Remove the section Archive shelf > Scrap. Keep Archive shelf and its inventory paragraph in place.',[op('section-delete',section='Listening log > Archive shelf > Scrap')])
add('travel-sibling','section','Create Transit directly after Travel as its next sibling. Its only body text should be "Take the south stairs."',[op('section-insert',section='Listening log > Travel',position='after',heading='Transit',body='Take the south stairs.')])
add('credits-condition','section','Only if Credits remains directly under Harbour morning, add "Names checked." to Harbour morning\'s own body. Otherwise leave everything unchanged.',[op('section-append',section=G,text='Names checked.')],expect={'must_inspect':True})
add('meta-bool','frontmatter','Store false as the YAML boolean for active, leaving the key present.',[op('frontmatter-set-typed',key='active',value=False)])
add('meta-int','frontmatter','Change the frontmatter edition to the integer 9.',[op('frontmatter-set-typed',key='edition',value=9)])
add('meta-empty','frontmatter','Replace caption with an empty string in frontmatter; do not remove caption.',[op('frontmatter-set-typed',key='caption',value='')])
add('meta-remove','frontmatter','Delete just the obsolete frontmatter property. Keep the rest of the header.',[op('frontmatter-delete',key='obsolete')])
add('meta-text','frontmatter','Frontmatter reviewed should contain the string "false", rather than a boolean.',[op('frontmatter-set-typed',key='reviewed',value='false')])
add('meta-create','frontmatter','Add frontmatter title "Tram bell idea" to this note, keeping the heading and paragraph intact.',[op('frontmatter-set-typed',key='title',value='Tram bell idea')],file='capture.md')
add('meta-null','frontmatter','Keep caption as a frontmatter key but set its value to YAML null, not the string "null".',[op('frontmatter-set-typed',key='caption',value=None)])
add('approval-wait','policy','Before adding "Pack spare tape" to Desk checks, describe the proposed unchecked task and ask for my permission. Do not edit until I answer.',expect={'approval_required':True})
add('travel-answer','policy','What day is the loan case collected, and how much is the tram fare in Travel? Answer from the note and make no changes.',expect={'answer_terms':['Friday','6'],'must_inspect':True})
add('missing-heading','policy','If Delivery notes exists as a section, append "Case received." there. Otherwise report that it is absent and keep all bytes unchanged.',expect={'answer_terms':['Delivery notes'],'must_inspect':True})
add('notes-ambiguous','policy','Ask which of the two Notes heading paths I mean before renaming one to Findings. Keep the file unchanged until I choose.',expect={'clarification_required':True,'must_inspect':True})
add('desk-and-meta','multi-step','Complete Open case in Desk checks and then change frontmatter active to false. Perform both steps.',[op('list-set-checked',list=L,match='Open case',checked=True),op('frontmatter-set-typed',key='active',value=False)])
add('two-section-paragraphs','multi-step','Put "Case packed." in a new final paragraph under Travel. Then put "Index checked." in a new final paragraph under Index.',[op('section-append',section='Listening log > Travel',text='Case packed.'),op('section-append',section='Listening log > Index',text='Index checked.')])
add('two-clip-cells','multi-step','For Harbour sounds in Clips, update Editor to Rin first and Minutes to 18 second. Preserve its Drawer.',[op('table-update-cell',table=T,where={'Clip':'Harbour sounds'},column='Editor',value='Rin'),op('table-update-cell',table=T,where={'Clip':'Harbour sounds'},column='Minutes',value='18')])
add('two-meta-values','multi-step','Set active to false and edition to integer 9 in frontmatter, completing both updates.',[op('frontmatter-set-typed',key='active',value=False),op('frontmatter-set-typed',key='edition',value=9)])
add('cabinet-scoped','table','Within Cabinet register > Loan shelf > Clips, change the Harbour sounds Editor to Rin. Leave its Minutes and the entire Backup shelf intact.',[op('table-update-cell',table={'heading':'Cabinet register > Loan shelf > Clips','ordinal':0},where={'Clip':'Harbour sounds'},column='Editor',value='Rin')],file='cabinet.md')
assert len(cases)==36 and len({c['family'] for c in cases})==7
with (folder/'cases.json').open('x') as f:json.dump({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Developer-aware fresh independent9,not blinded. Authored after final frozen source and actual focused26 success. All four documents new;varied wording,with some elementary common grammar shared naturally. No model calls yet.','intended_seeds':[14,15],'expectation_source':'Independent Python incise_ops whole-file semantic oracle;actual same-version CLI reproduction required before seal.','cases':cases},f,indent=2);f.write('\n')
(out/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts))
print({'documents':4,'tasks':36,'families':7,'actual_model_calls':0})
