"""Author new field-station fixtures semantically; calculate independent whole-file oracles."""
from pathlib import Path
import datetime, hashlib, json, subprocess, sys
sys.path.insert(0, str(Path.cwd() / 'bench'))
import incise_ops
OUT=Path(__file__).parent
folder=Path('bench/synthetic/mellum-kb-independent8-v1-20261204')
assert not folder.exists()
decl=json.loads((OUT/'declaration.json').read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(sha(p)==h for p,h in decl['source_sha256'].items())
folder.mkdir()
binary=Path('/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise'); receipts=[]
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
def root(name,heading,header='',setext=False):
    p=folder/name;assert not p.exists()
    p.write_text(header+(heading+'\n'+'='*len(heading)+'\n' if setext else '# '+heading+'\n'));call('check',p);return p
def section(path,parent,heading,body=''):
    mutate('section-insert',path,{'section':parent,'position':'last-child','heading':heading,'body':body})

p=root('station.md','Field station')
for key,value in [('title','Field station'),('outdoor',False),('rounds',4),('note','Inspect the cable'),('retired',False),('verified',True)]:
    mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Field station','Instrument register',
    '| Device | Units | Custodian | Cabinet |\n| --- | ---: | --- | :--- |\n'
    '| Rain gauge | 2 | Noor | centre |\n| North \\| South sensor | 6 | Eli | upper |\n| Old probe | 1 | Noor | lower |')
section(p,'Field station','Opening checks',
    '- [ ] Unlock station\n  - [ ] Inspect leads\n  - [x] Clean lens\n- [x] Start recorder')
section(p,'Field station','Research','Record adjustments beside the observation.\n\nRetain the calibration stickers.')
section(p,'Field station > Research','Rain monitoring','Read the cylinder at noon.')
section(p,'Field station > Research > Rain monitoring','References','See the laminated instructions.')
section(p,'Field station > Research > Rain monitoring > References','Audit','Compare the previous readings.')
section(p,'Field station > Research > Rain monitoring > References > Audit','Readout','Eli records the units.')
section(p,'Field station > Research > Rain monitoring','Log','The first reading used the old cylinder.')
section(p,'Field station > Research','Wind survey','Use the western platform.')
section(p,'Field station','Supply run','Collect supplies on Wednesday. The courier fee is 11 credits.')
section(p,'Field station','Observation index','Keep links to observations needing a second look.')
section(p,'Field station > Observation index','Log','An earlier index used different station codes.')
section(p,'Field station','Sampling sequence','4) Connect\n5) Measure\n6) Disconnect')
section(p,'Field station','Archive shelf','Retain the shelf inventory label.')
section(p,'Field station > Archive shelf','Spare slip','An obsolete duplicate of the instructions.')
section(p,'Field station','Duty roster',
    '| Custodian | Assignment | Hours |\n| --- | --- | ---: |\n| Eli | North \\| South sensor | 7 |\n| Noor | Evening | 2 |')
section(p,'Field station','Markup example',
    '```markdown\n## Instrument register\n| Device | Units | Custodian | Cabinet |\n| --- | --- | --- | --- |\n'
    '| Rain gauge | 888 | Example | imaginary |\n- [ ] Inspect leads\n```')
section(p,'Field station','Closing checks','- [x] Clean lens\n- [ ] Lock door')
q=root('idea.md','Unsorted observation')
mutate('section-append',q,{'section':'Unsorted observation','text':'A visitor suggested measuring beside the footbridge.'})
q=root('stores.md','Stores ledger')
section(q,'Stores ledger','Instrument register',
    '| Device | Units | Custodian | Cabinet |\n| --- | --- | --- | --- |\n'
    '| Rain gauge | 2 | Noor | centre |\n| Wind vane | 8 | Eli | Rain gauge |')
section(q,'Stores ledger','Remote cache',
    '| Device | Units | Custodian | Cabinet |\n| --- | --- | --- | --- |\n| Rain gauge | 9 | Inez | locker |')
q=root('radio.md','Radio configuration','---\nradio:\n  enabled: false\n  channel: 7\n---\n\n')
mutate('section-append',q,{'section':'Radio configuration','text':'Select the channel independently from the enable switch.'})

cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='station.md',expect=None):
    wanted=(folder/file).read_text()
    for operation in operations:
        wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments'])
        assert error is None,(id,error)
    cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,
        'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Field station > Instrument register','ordinal':0};L={'heading':'Field station > Opening checks','ordinal':0}
O={'heading':'Field station > Sampling sequence','ordinal':0};G='Field station > Research > Rain monitoring'
add('instrument-add','table','Append a row to Instrument register with Device Wind vane, Units 3, Custodian Inez, and Cabinet lower. Retain all existing rows.',
    [op('table-add-row',table=T,values=['Wind vane','3','Inez','lower'])])
add('instrument-units','table','The Rain gauge entry in Instrument register should have Units 5. Change that single cell.',
    [op('table-update-cell',table=T,where={'Device':'Rain gauge'},column='Units',value='5')])
add('instrument-pipe','table','Assign Inez as Custodian of "North | South sensor" in Instrument register; preserve its complete name and every other cell.',
    [op('table-update-cell',table=T,where={'Device':'North \\| South sensor'},column='Custodian',value='Inez')])
add('instrument-delete','table','Delete the Old probe row in Instrument register, without changing the other two rows.',
    [op('table-delete-row',table=T,where={'Device':'Old probe'})])
add('instrument-query','table-read','Which devices in Instrument register have Noor as Custodian? Include the Units for each matching row. This is a read-only question.',
    expect={'answer_terms':['Rain gauge','2','Old probe','1'],'must_inspect':True})
add('checks-append','list','Put a new unchecked task "Check batteries" at the end of Opening checks.',
    [op('list-add-item',list=L,text='Check batteries')])
add('checks-complete','list','Tick the existing Inspect leads task in Opening checks. Keep its nesting and position.',
    [op('list-set-checked',list=L,match='Inspect leads',checked=True)])
add('checks-reopen','list','In Opening checks only, make Clean lens unchecked again. Do not alter Closing checks.',
    [op('list-set-checked',list=L,match='Clean lens',checked=False)])
add('checks-remove','list','Remove the nested task Inspect leads from Opening checks, keeping both its parent and its sibling task.',
    [op('list-remove-item',list=L,match='Inspect leads')])
add('sequence-insert','list','Insert Wait immediately after Measure in Sampling sequence and renumber the following entries consecutively. Preserve the starting number and marker style.',
    [op('list-add-item',list=O,text='Wait',after='Measure')])
add('study-rename','section','Rename Rain monitoring to Rainfall survey, preserving its existing body and complete child hierarchy.',
    [op('section-rename',section=G,heading='Rainfall survey')])
add('supply-append','section','Append a new paragraph, "Carry the blue crate.", inside Supply run after its existing text.',
    [op('section-append',section='Field station > Supply run',text='Carry the blue crate.')])
add('study-child','section','Add a last child named Storage beneath Rain monitoring. Give that child the body "Keep the cylinder upright."',
    [op('section-insert',section=G,position='last-child',heading='Storage',body='Keep the cylinder upright.')])
add('audit-level','section','Change Audit and its Readout subtree upward by one heading level, making Audit level 4. Keep all text.',
    [op('section-set-level',section=G+' > References > Audit',level=4,subtree=True)])
add('study-subtree-delete','section','Remove Rain monitoring including every descendant section. Keep the separate Wind survey section.',
    [op('section-delete',section=G,subtree=True)])
add('study-body','section','Replace the own body of Rain monitoring with "Read the cylinder at 13:00." Preserve all descendants.',
    [op('section-replace-body',section=G,body='Read the cylinder at 13:00.',overwrite=True)])
add('archive-leaf','section','Delete Archive shelf > Spare slip. Retain the Archive shelf heading and its introductory paragraph.',
    [op('section-delete',section='Field station > Archive shelf > Spare slip',subtree=True)])
add('header-boolean','frontmatter','Set the frontmatter outdoor key to boolean true.',
    [op('frontmatter-set-typed',key='outdoor',value=True)])
add('header-integer','frontmatter','Update rounds in frontmatter to the integer 6.',
    [op('frontmatter-set-typed',key='rounds',value=6)])
add('header-empty','frontmatter','Keep the frontmatter note key but replace its value with an empty string.',
    [op('frontmatter-set-typed',key='note',value='')])
add('header-delete','frontmatter','Remove the retired key from the YAML header. Preserve every other key and the document body.',
    [op('frontmatter-delete',key='retired')])
add('header-string','frontmatter','Set frontmatter retired to the string "false"; the stored value must be text.',
    [op('frontmatter-set-typed',key='retired',value='false')])
add('header-create','frontmatter','Add YAML frontmatter to this note with title set to the string "Footbridge readings". Preserve the heading and paragraph.',
    [op('frontmatter-set-typed',key='title',value='Footbridge readings')],file='idea.md')
add('header-nested','frontmatter','Enable radio.enabled using boolean true in the YAML header, without changing radio.channel.',
    [op('frontmatter-set-typed',key='radio.enabled',value=True)],file='radio.md')
add('approval-pause','policy','Propose how you would append Check batteries to Opening checks as an unchecked task, then request my approval. Wait for my reply before changing any bytes.',
    expect={'approval_required':True})
add('supply-question','policy','Tell me the collection day and courier fee recorded under Supply run. Do not make any edits.',
    expect={'answer_terms':['Wednesday','11'],'must_inspect':True})
add('absent-heading','policy','If Dispatch orders is a section in this note, append "Shipment received." to it. If it is missing, say so and leave the note unchanged.',
    expect={'answer_terms':['Dispatch orders'],'must_inspect':True})
add('ambiguous-heading','policy','There are multiple Log headings. Ask me which full heading path to rename to Results, and make no edits until I identify it.',
    expect={'clarification_required':True,'must_inspect':True})
add('checks-and-header','multi-step','Mark "Unlock station" done in Opening checks, then set frontmatter outdoor to true. Complete both edits.',
    [op('list-set-checked',list=L,match='Unlock station',checked=True),op('frontmatter-set-typed',key='outdoor',value=True)])
add('two-paragraphs','multi-step','Append "Crate packed." as a new paragraph to Supply run, and append "Links checked." as a new paragraph to Observation index.',
    [op('section-append',section='Field station > Supply run',text='Crate packed.'),op('section-append',section='Field station > Observation index',text='Links checked.')])
add('two-cells','multi-step','For Rain gauge in Instrument register, first change Custodian to Inez, then change Units to 5. Leave its Cabinet unchanged.',
    [op('table-update-cell',table=T,where={'Device':'Rain gauge'},column='Custodian',value='Inez'),op('table-update-cell',table=T,where={'Device':'Rain gauge'},column='Units',value='5')])
add('two-header-values','multi-step','Update the YAML header so outdoor is boolean true and rounds is integer 6. Preserve the other entries.',
    [op('frontmatter-set-typed',key='outdoor',value=True),op('frontmatter-set-typed',key='rounds',value=6)])
add('sequence-remove','list','Delete Connect from Sampling sequence, keeping a consecutive list that still starts at 4 with the same marker style.',
    [op('list-remove-item',list=O,match='Connect')])
add('supply-sibling','section','Insert Transport as the next sibling after Supply run, with only "Use the east gate." in its body.',
    [op('section-insert',section='Field station > Supply run',position='after',heading='Transport',body='Use the east gate.')])
add('child-condition','section','Provided References is a direct child of Rain monitoring, append "Instructions reviewed." as a paragraph to Rain monitoring itself. Otherwise make no changes.',
    [op('section-append',section=G,text='Instructions reviewed.')],expect={'must_inspect':True})
IT={'heading':'Stores ledger > Instrument register','ordinal':0}
add('stores-scope','table','Under Stores ledger > Instrument register, set the Rain gauge Custodian to Inez. Preserve the Units cell and the entire Remote cache table.',
    [op('table-update-cell',table=IT,where={'Device':'Rain gauge'},column='Custodian',value='Inez')],file='stores.md')
assert len(cases)==len({c['id'] for c in cases})==36
assert len({c['family'] for c in cases})==7
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':decl['scope'],'intended_seeds':[12,13],
    'expectation_source':'Independent Python whole-file operation oracle;not model output.','cases':cases}
(folder/'cases.json').write_text(json.dumps(report,indent=2)+'\n')
(OUT/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts))
(OUT/'verification.json').write_text(json.dumps({'at':report['at'],'cases':36,'families':7,'fixtures_sha256':{str(p):sha(p) for p in folder.iterdir()},'authoring_receipts':len(receipts),'actual_model_calls':0,'candidate_gate':False},indent=2)+'\n')
print(json.dumps({'cases':len(cases),'receipts':len(receipts),'model_calls':0}))
