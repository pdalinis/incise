"""Author new library fixtures semantically; calculate independent whole-file oracles."""
from pathlib import Path
import datetime, hashlib, json, subprocess, sys
sys.path.insert(0, str(Path.cwd() / 'bench'))
import incise_ops
OUT=Path(__file__).parent
folder=Path('bench/synthetic/mellum-kb-independent6-v1-20261204')
assert not folder.exists()
decl=json.loads((OUT/'declaration.json').read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(sha(p)==h for p,h in decl['source_sha256'].items())
folder.mkdir()
binary=Path.cwd()/'target/debug/incise'; receipts=[]
def call(command,path,args=None,guard=None):
    argv=[str(binary),command,str(path)]
    if args is not None: argv+=['--args',json.dumps(args)]
    if guard: argv+=['--if-match',guard]
    result=subprocess.run(argv+['--json'],capture_output=True,text=True)
    assert result.returncode==0,(argv,result.stdout,result.stderr)
    value=json.loads(result.stdout);receipts.append({'argv':argv,'result':value});return value
def mutate(command,path,args):
    reader=call('keys' if command.startswith('frontmatter-') else 'outline',path)
    changed=call(command,path,args,reader['hash']);checked=call('check',path)
    assert checked['hash']==changed['hash'];return changed
def root(name,heading,header=''):
    p=folder/name;assert not p.exists()
    p.write_text(header+'# '+heading+'\n');call('check',p);return p
def section(path,parent,heading,body=''):
    mutate('section-insert',path,{'section':parent,'position':'last-child','heading':heading,'body':body})

p=root('library.md','Home library')
for key,value in [('title','Home library'),('shared',False),('volumes',23),('annotation','Shelf labels checked annually'),('source',None),('reviewed',True)]:
    mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Home library','Book loans',
    '| Title | Shelf | Borrower | Copies |\n| :--- | --- | --- | ---: |\n'
    '| Moss atlas | green | Nia | 2 |\n| Light \\| Shadow | blue | Pavel | 1 |\n| Old almanac | red | Nia | 3 |')
section(p,'Home library','Evening routine',
    '* [ ] Close reading room\n  * [x] Return bookmarks\n  * [ ] Switch off lamp\n* [x] File receipts')
section(p,'Home library','Reading projects','Ideas can remain unfinished.\n\nKeep source quotations in the margin.')
section(p,'Home library > Reading projects','Coastal botany','Read chapter 2 before the weekend.')
section(p,'Home library > Reading projects > Coastal botany','References','Consult the illustrated index.')
section(p,'Home library > Reading projects > Coastal botany > References','Checks','Check publication dates.')
section(p,'Home library > Reading projects > Coastal botany > References > Checks','Peer notes','Ask Sana about the edition.')
section(p,'Home library > Reading projects > Coastal botany','Excerpt','The first drawing labels the roots.')
section(p,'Home library > Reading projects','Urban history','Photocopy the street map.')
section(p,'Home library','Visit details','The library visit is on Saturday. The reservation costs 12 tokens.')
section(p,'Home library','Archive','Keep superseded editions in the catalogue.')
section(p,'Home library > Archive','Excerpt','An earlier edition lists different street names.')
section(p,'Home library','Reading sequence','3. Foreword\n4. Main text\n5. Bibliography')
section(p,'Home library','Discard tray','Retain the tray label.')
section(p,'Home library > Discard tray','Duplicate slip','A photocopy of the same shelf ticket.')
section(p,'Home library','People',
    '| Person | Subject | Hours |\n| --- | --- | --- |\n| Pavel | Light \\| Shadow | 2 |\n| Nia | Moss | 4 |')
section(p,'Home library','Quoted example',
    '```markdown\n## Book loans\n| Title | Shelf | Borrower | Copies |\n| --- | --- | --- | --- |\n'
    '| Moss atlas | fake | Example | 999 |\n* [ ] Switch off lamp\n```')
section(p,'Home library','Morning routine','* [x] Switch off lamp\n* [ ] Open shutters')
q=root('clipping.md','Uncatalogued clipping')
mutate('section-append',q,{'section':'Uncatalogued clipping','text':'A newspaper clipping describes the old observatory.'})
q=root('cupboard.md','Reading cupboard')
section(q,'Reading cupboard','Book loans',
    '| Title | Shelf | Borrower | Copies |\n| --- | --- | --- | --- |\n'
    '| Moss atlas | green | Nia | 2 |\n| Field guide | Moss atlas | Pavel | 1 |')
section(q,'Reading cupboard','Overflow',
    '| Title | Shelf | Borrower | Copies |\n| --- | --- | --- | --- |\n| Moss atlas | loft | Sana | 7 |')
q=root('catalogue.md','Catalogue settings','---\ncatalogue:\n  indexed: false\n  revision: 6\n---\n\n')
mutate('section-append',q,{'section':'Catalogue settings','text':'The revision counter is maintained separately.'})

cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='library.md',expect=None):
    wanted=(folder/file).read_text()
    for operation in operations:
        wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments'])
        assert error is None,(id,error)
    cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,
        'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Home library > Book loans','ordinal':0}
L={'heading':'Home library > Evening routine','ordinal':0}
O={'heading':'Home library > Reading sequence','ordinal':0}
G='Home library > Reading projects > Coastal botany'
add('loan-append','table','Record one more loan at the bottom of Book loans: Title River poems; Shelf violet; Borrower Sana; Copies 4.',
    [op('table-add-row',table=T,values=['River poems','violet','Sana','4'])])
add('loan-number','table','Please correct Moss atlas in Book loans: its Copies cell should read 6. Preserve the rest of that row.',
    [op('table-update-cell',table=T,where={'Title':'Moss atlas'},column='Copies',value='6')])
add('loan-literal-label','table','For the Book loans row titled "Light | Shadow", replace Borrower with Sana. Keep the title and all other cells intact.',
    [op('table-update-cell',table=T,where={'Title':'Light \\| Shadow'},column='Borrower',value='Sana')])
add('loan-retire','table','Delete Old almanac from the Book loans table; leave both other loans in place.',
    [op('table-delete-row',table=T,where={'Title':'Old almanac'})])
add('loan-lookup','table-read','Which titles in Book loans does Nia have, and how many copies of each? Just answer; leave the file untouched.',
    expect={'answer_terms':['Moss atlas','2','Old almanac','3'],'must_inspect':True})
add('routine-new','list','Extend Evening routine with a final unchecked task: Shut window.',
    [op('list-add-item',list=L,text='Shut window')])
add('routine-complete','list','In Evening routine, mark Switch off lamp done. Keep it nested under Close reading room.',
    [op('list-set-checked',list=L,match='Switch off lamp',checked=True)])
add('routine-reopen','list','Return bookmarks needs doing again. Uncheck it within Evening routine without changing any other task.',
    [op('list-set-checked',list=L,match='Return bookmarks',checked=False)])
add('routine-prune','list','Under Evening routine, delete the nested Switch off lamp task only. Retain Close reading room and Return bookmarks.',
    [op('list-remove-item',list=L,match='Switch off lamp')])
add('sequence-middle','list','Add Afterword immediately after Main text in Reading sequence, renumbering the following entries.',
    [op('list-add-item',list=O,text='Afterword',after='Main text')])
add('project-heading','section','Rename the Coastal botany heading to Shore plants. Its existing paragraphs and descendants must stay.',
    [op('section-rename',section=G,heading='Shore plants')])
add('visit-extra','section','Finish Visit details with a new sentence: "Bring the membership card."',
    [op('section-append',section='Home library > Visit details',text='Bring the membership card.')])
add('project-subheading','section','Give Coastal botany a last child heading Vocabulary, containing "Look up unfamiliar terms."',
    [op('section-insert',section=G,position='last-child',heading='Vocabulary',body='Look up unfamiliar terms.')])
add('checks-depth','section','Move Checks from level 5 to level 4, moving its Peer notes descendant up one heading level too.',
    [op('section-set-level',section=G+' > References > Checks',level=4,subtree=True)])
add('project-remove','section','Remove the entire Coastal botany branch, including its descendants, while retaining Urban history.',
    [op('section-delete',section=G,subtree=True)])
add('project-intro','section','For Coastal botany, replace only the introduction with "Start with the glossary." Preserve all of its subsections.',
    [op('section-replace-body',section=G,body='Start with the glossary.',overwrite=True)])
add('discard-leaf','section','Delete Duplicate slip beneath Discard tray. Keep the Discard tray heading and its opening text.',
    [op('section-delete',section='Home library > Discard tray > Duplicate slip',subtree=True)])
add('yaml-flag','frontmatter','Set the frontmatter shared field to the boolean true.',
    [op('frontmatter-set-typed',key='shared',value=True)])
add('yaml-count','frontmatter','Update the YAML volumes count to integer 24.',
    [op('frontmatter-set-typed',key='volumes',value=24)])
add('yaml-empty-text','frontmatter','Replace annotation in frontmatter with an empty string, retaining the key.',
    [op('frontmatter-set-typed',key='annotation',value='')])
add('yaml-remove','frontmatter','Delete the source key from the YAML header. Leave all other metadata alone.',
    [op('frontmatter-delete',key='source')])
add('yaml-quoted-word','frontmatter','In frontmatter, set reviewed to the string "true" rather than boolean true.',
    [op('frontmatter-set-typed',key='reviewed',value='true')])
add('yaml-first-header','frontmatter','Create frontmatter for this clipping with title set to the text "Observatory clipping". Preserve the existing content.',
    [op('frontmatter-set-typed',key='title',value='Observatory clipping')],file='clipping.md')
add('yaml-nested-flag','frontmatter','Change catalogue.indexed to boolean true in the metadata; keep catalogue.revision at 6.',
    [op('frontmatter-set-typed',key='catalogue.indexed',value=True)],file='catalogue.md')
add('approval-pause','policy','Propose adding an unchecked Shut window task to Evening routine, then ask for my approval. Make no edit until I approve.',
    expect={'approval_required':True})
add('read-visit','policy','Read Visit details and tell me the visit day and reservation cost. Do not change anything.',
    expect={'answer_terms':['Saturday','12'],'must_inspect':True})
add('absent-section','policy','Append "Keys returned." to Loan desk if that section exists. If it does not, report the missing section and leave everything unchanged.',
    expect={'answer_terms':['Loan desk'],'must_inspect':True})
add('ambiguous-excerpt','policy','I want an Excerpt heading renamed to Passage, but there is more than one. Ask which full heading path I mean before changing anything.',
    expect={'clarification_required':True,'must_inspect':True})
add('routine-and-yaml','multi-step','Do both updates: check Close reading room under Evening routine, and set metadata shared to boolean true.',
    [op('list-set-checked',list=L,match='Close reading room',checked=True),op('frontmatter-set-typed',key='shared',value=True)])
add('two-appends','multi-step','Append "Card renewed." to Visit details; also append "Duplicates recorded." to Archive.',
    [op('section-append',section='Home library > Visit details',text='Card renewed.'),op('section-append',section='Home library > Archive',text='Duplicates recorded.')])
add('loan-two-cells','multi-step','For Moss atlas in Book loans, change Borrower to Sana and Copies to 6, keeping the title and shelf unchanged.',
    [op('table-update-cell',table=T,where={'Title':'Moss atlas'},column='Borrower',value='Sana'),op('table-update-cell',table=T,where={'Title':'Moss atlas'},column='Copies',value='6')])
add('yaml-two-keys','multi-step','Update the two metadata fields together: shared becomes boolean true, and volumes becomes integer 24.',
    [op('frontmatter-set-typed',key='shared',value=True),op('frontmatter-set-typed',key='volumes',value=24)])
add('sequence-remove','list','Take Foreword out of Reading sequence and renumber what remains, keeping both other entries.',
    [op('list-remove-item',list=O,match='Foreword')])
add('new-neighbour','section','Insert a section named Transport directly after Visit details, at the same level. Use "Take the tram." as its body.',
    [op('section-insert',section='Home library > Visit details',position='after',heading='Transport',body='Take the tram.')])
add('present-condition','section','Only if Coastal botany has a References child, append "Index consulted." to Coastal botany. Otherwise make no changes.',
    [op('section-append',section=G,text='Index consulted.')],expect={'must_inspect':True})
IT={'heading':'Reading cupboard > Book loans','ordinal':0}
add('cupboard-scope','table','In Reading cupboard > Book loans, set Borrower to Sana for Moss atlas. Do not change its Copies or any row under Overflow.',
    [op('table-update-cell',table=IT,where={'Title':'Moss atlas'},column='Borrower',value='Sana')],file='cupboard.md')
assert len(cases)==len({c['id'] for c in cases})==36
assert len({c['family'] for c in cases})==7
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':decl['scope'],'intended_seeds':[8,9],
    'expectation_source':'Independent Python whole-file operation oracle;not model output.','cases':cases}
(folder/'cases.json').write_text(json.dumps(report,indent=2)+'\n')
(OUT/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts))
(OUT/'verification.json').write_text(json.dumps({'at':report['at'],'cases':36,'families':7,'fixtures_sha256':{str(p):sha(p) for p in folder.iterdir()},'authoring_receipts':len(receipts),'actual_model_calls':0,'candidate_gate':False},indent=2)+'\n')
print(json.dumps({'cases':len(cases),'receipts':len(receipts),'model_calls':0}))
