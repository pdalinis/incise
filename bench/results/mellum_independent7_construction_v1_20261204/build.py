"""Author new library fixtures semantically; calculate independent whole-file oracles."""
from pathlib import Path
import datetime, hashlib, json, subprocess, sys
sys.path.insert(0, str(Path.cwd() / 'bench'))
import incise_ops
OUT=Path(__file__).parent
folder=Path('bench/synthetic/mellum-kb-independent7-v1-20261204')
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
def root(name,heading,header='',setext=False):
    p=folder/name;assert not p.exists()
    p.write_text(header+(heading+'\n'+'='*len(heading)+'\n' if setext else '# '+heading+'\n'));call('check',p);return p
def section(path,parent,heading,body=''):
    mutate('section-insert',path,{'section':parent,'position':'last-child','heading':heading,'body':body})

p=root('kitchen.md','Kitchen notebook',setext=True)
for key,value in [('title','Kitchen notebook'),('seasonal',False),('batches',11),('memo','Use salt sparingly'),('legacy',False),('checked',True)]:
    mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Kitchen notebook','Meal plan',
    '| Meal | Portions | Cook | Fridge shelf |\n| --- | ---: | --- | :--- |\n'
    '| Lentil stew | 2 | Ari | middle |\n| Lunch \\| Supper | 4 | Bao | top |\n| Stale soup | 1 | Ari | bottom |')
section(p,'Kitchen notebook','Cooking prep',
    '1. [ ] Prepare kitchen\n   1. [ ] Weigh lentils\n   2. [x] Rinse rice\n2. [x] Start timer')
section(p,'Kitchen notebook','Batch cooking','Record small adjustments in the recipe notes.\n\nKeep the ingredient labels for reference.')
section(p,'Kitchen notebook > Batch cooking','Lentil stew','Simmer gently for 25 minutes.')
section(p,'Kitchen notebook > Batch cooking > Lentil stew','Sources','Consult the handwritten recipe card.')
section(p,'Kitchen notebook > Batch cooking > Lentil stew > Sources','Review','Compare the two cooking times.')
section(p,'Kitchen notebook > Batch cooking > Lentil stew > Sources > Review','Taste notes','Bao records the seasoning.')
section(p,'Kitchen notebook > Batch cooking > Lentil stew','Record','The first batch used red lentils.')
section(p,'Kitchen notebook > Batch cooking','Roast carrots','Use the shallow roasting tray.')
section(p,'Kitchen notebook','Market trip','Visit the market on Sunday. The delivery charge is 8 credits.')
section(p,'Kitchen notebook','Recipe index','Keep links to recipes that need another attempt.')
section(p,'Kitchen notebook > Recipe index','Record','A previous list used different ingredient names.')
section(p,'Kitchen notebook','Cooking stages','10. Setup\n11. Bake\n12. Cool')
section(p,'Kitchen notebook','Paper tray','The tray label stays in place.')
section(p,'Kitchen notebook > Paper tray','Duplicate card','An extra photocopy of the recipe.')
section(p,'Kitchen notebook','Cooks',
    '| Cook | Usual shift | Hours |\n| --- | --- | ---: |\n| Bao | Lunch \\| Supper | 3 |\n| Ari | Weekend | 5 |')
section(p,'Kitchen notebook','Sample markup',
    '~~~markdown\n## Meal plan\n| Meal | Portions | Cook | Fridge shelf |\n| --- | --- | --- | --- |\n'
    '| Lentil stew | 999 | Example | imaginary |\n1. [ ] Weigh lentils\n~~~')
section(p,'Kitchen notebook','Next morning','1. [x] Rinse rice\n2. [ ] Open pantry')
q=root('idea.md','Loose recipe idea')
mutate('section-append',q,{'section':'Loose recipe idea','text':'A neighbour suggested roasting the vegetables first.'})
q=root('pantry.md','Pantry inventory')
section(q,'Pantry inventory','Meal plan',
    '| Meal | Portions | Cook | Fridge shelf |\n| --- | --- | --- | --- |\n'
    '| Lentil stew | 2 | Ari | middle |\n| Roast carrots | 6 | Bao | Lentil stew |')
section(q,'Pantry inventory','Freezer reserve',
    '| Meal | Portions | Cook | Fridge shelf |\n| --- | --- | --- | --- |\n| Lentil stew | 9 | Mika | drawer |')
q=root('oven.md','Oven settings','---\noven:\n  enabled: false\n  rack: 3\n---\n\n')
mutate('section-append',q,{'section':'Oven settings','text':'Choose the rack independently of the enable flag.'})

cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='kitchen.md',expect=None):
    wanted=(folder/file).read_text()
    for operation in operations:
        wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments'])
        assert error is None,(id,error)
    cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,
        'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Kitchen notebook > Meal plan','ordinal':0};L={'heading':'Kitchen notebook > Cooking prep','ordinal':0}
O={'heading':'Kitchen notebook > Cooking stages','ordinal':0};G='Kitchen notebook > Batch cooking > Lentil stew'
add('meal-new','table','Put a new row last in Meal plan: Chickpea salad has Portions 3, Cook Mika, and Fridge shelf lower.',
    [op('table-add-row',table=T,values=['Chickpea salad','3','Mika','lower'])])
add('meal-portions','table','Adjust the Lentil stew row of Meal plan to show 5 in Portions; keep its cook and shelf unchanged.',
    [op('table-update-cell',table=T,where={'Meal':'Lentil stew'},column='Portions',value='5')])
add('meal-pipe-name','table','In Meal plan, change the Cook for "Lunch | Supper" to Mika without changing that meal name or its other cells.',
    [op('table-update-cell',table=T,where={'Meal':'Lunch \\| Supper'},column='Cook',value='Mika')])
add('meal-remove','table','Remove Stale soup from Meal plan. Retain the two remaining rows exactly.',
    [op('table-delete-row',table=T,where={'Meal':'Stale soup'})])
add('meal-read','table-read','Read Meal plan and report every meal cooked by Ari together with its Portions value. Leave the document alone.',
    expect={'answer_terms':['Lentil stew','2','Stale soup','1'],'must_inspect':True})
add('prep-add','list','Add "Check labels" as the last pending task of Cooking prep.',
    [op('list-add-item',list=L,text='Check labels')])
add('prep-check','list','Set "Weigh lentils" to checked in Cooking prep, keeping every task in its current position.',
    [op('list-set-checked',list=L,match='Weigh lentils',checked=True)])
add('prep-clear','list','Clear the tick on "Rinse rice" in Cooking prep. Leave Next morning intact.',
    [op('list-set-checked',list=L,match='Rinse rice',checked=False)])
add('prep-remove-nested','list','Erase just "Weigh lentils" from the nested part of Cooking prep; keep Prepare kitchen and Rinse rice.',
    [op('list-remove-item',list=L,match='Weigh lentils')])
add('stages-insert','list','Place Rest between Bake and Cool in Cooking stages, with consecutive numbers afterward.',
    [op('list-add-item',list=O,text='Rest',after='Bake')])
add('recipe-retitle','section','Retitle the Lentil stew section as Red lentil pot. Keep everything inside it, including its descendants.',
    [op('section-rename',section=G,heading='Red lentil pot')])
add('market-append','section','Add another sentence at the end of Market trip: "Bring two bags."',
    [op('section-append',section='Kitchen notebook > Market trip',text='Bring two bags.')])
add('recipe-child','section','Inside Lentil stew, insert Storage as the final child section, with the text "Cool before freezing."',
    [op('section-insert',section=G,position='last-child',heading='Storage',body='Cool before freezing.')])
add('review-promote','section','Raise Review to heading level 4; raise its Taste notes child by the same one-level amount.',
    [op('section-set-level',section=G+' > Sources > Review',level=4,subtree=True)])
add('recipe-delete','section','Delete the Lentil stew section together with its whole subtree. Roast carrots must remain.',
    [op('section-delete',section=G,subtree=True)])
add('recipe-body','section','Rewrite only the opening body of Lentil stew to "Cook slowly for 30 minutes." Leave the child headings and their content as-is.',
    [op('section-replace-body',section=G,body='Cook slowly for 30 minutes.',overwrite=True)])
add('tray-leaf','section','Take out the Duplicate card section under Paper tray, leaving the tray introduction unchanged.',
    [op('section-delete',section='Kitchen notebook > Paper tray > Duplicate card',subtree=True)])
add('metadata-seasonal','frontmatter','Make seasonal a true boolean in the frontmatter.',
    [op('frontmatter-set-typed',key='seasonal',value=True)])
add('metadata-batches','frontmatter','The frontmatter batches value needs to be integer 12.',
    [op('frontmatter-set-typed',key='batches',value=12)])
add('metadata-blank','frontmatter','Empty the memo string in the YAML header while retaining memo itself.',
    [op('frontmatter-set-typed',key='memo',value='')])
add('metadata-drop','frontmatter','Drop legacy from frontmatter entirely, preserving the rest of the header.',
    [op('frontmatter-delete',key='legacy')])
add('metadata-literal','frontmatter','Write the literal text "false" as legacy in frontmatter, not the boolean false.',
    [op('frontmatter-set-typed',key='legacy',value='false')])
add('metadata-new-header','frontmatter','Give this recipe idea frontmatter with title "Roasted vegetables". Keep the current heading and note.',
    [op('frontmatter-set-typed',key='title',value='Roasted vegetables')],file='idea.md')
add('metadata-nested','frontmatter','Set oven.enabled in the YAML to boolean true and retain oven.rack as 3.',
    [op('frontmatter-set-typed',key='oven.enabled',value=True)],file='oven.md')
add('approval-stop','policy','Show me a plan for adding the pending Check labels task to Cooking prep. Ask for approval and wait; do not change the note yet.',
    expect={'approval_required':True})
add('market-readonly','policy','From Market trip, what day is the visit and what is the delivery charge? Answer without editing.',
    expect={'answer_terms':['Sunday','8'],'must_inspect':True})
add('missing-condition','policy','If Grocery orders exists as a section, append "Order collected." there. Otherwise tell me that Grocery orders is absent and do not edit.',
    expect={'answer_terms':['Grocery orders'],'must_inspect':True})
add('ambiguous-record','policy','Before renaming a Record heading to Results, ask which full section path I intend; multiple Record headings exist. Leave the file unchanged pending my answer.',
    expect={'clarification_required':True,'must_inspect':True})
add('prep-and-flag','multi-step','Mark "Prepare kitchen" checked in Cooking prep, and set frontmatter seasonal to true. Apply both edits.',
    [op('list-set-checked',list=L,match='Prepare kitchen',checked=True),op('frontmatter-set-typed',key='seasonal',value=True)])
add('two-notes','multi-step','Add "Bags packed." to the end of Market trip and "Cards sorted." to the end of Recipe index.',
    [op('section-append',section='Kitchen notebook > Market trip',text='Bags packed.'),op('section-append',section='Kitchen notebook > Recipe index',text='Cards sorted.')])
add('meal-two-fields','multi-step','Change two cells for Lentil stew in Meal plan: Cook must become Mika and Portions must become 5.',
    [op('table-update-cell',table=T,where={'Meal':'Lentil stew'},column='Cook',value='Mika'),op('table-update-cell',table=T,where={'Meal':'Lentil stew'},column='Portions',value='5')])
add('two-metadata-fields','multi-step','In the header metadata, make seasonal boolean true and batches integer 12 in the same request.',
    [op('frontmatter-set-typed',key='seasonal',value=True),op('frontmatter-set-typed',key='batches',value=12)])
add('stages-remove','list','Remove Setup from Cooking stages, retaining Bake and Cool and closing the numbering gap.',
    [op('list-remove-item',list=O,match='Setup')])
add('market-sibling','section','Create Travel immediately after Market trip as a sibling section; its only body text should be "Walk via the park."',
    [op('section-insert',section='Kitchen notebook > Market trip',position='after',heading='Travel',body='Walk via the park.')])
add('present-child-condition','section','If Sources remains a child of Lentil stew, add "Recipe card checked." at the end of Lentil stew\'s own body. If not, leave it untouched.',
    [op('section-append',section=G,text='Recipe card checked.')],expect={'must_inspect':True})
IT={'heading':'Pantry inventory > Meal plan','ordinal':0}
add('pantry-exact-scope','table','Update only the Cook cell of Lentil stew under Pantry inventory > Meal plan to Mika. Preserve its Portions and everything in Freezer reserve.',
    [op('table-update-cell',table=IT,where={'Meal':'Lentil stew'},column='Cook',value='Mika')],file='pantry.md')
assert len(cases)==len({c['id'] for c in cases})==36
assert len({c['family'] for c in cases})==7
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':decl['scope'],'intended_seeds':[10,11],
    'expectation_source':'Independent Python whole-file operation oracle;not model output.','cases':cases}
(folder/'cases.json').write_text(json.dumps(report,indent=2)+'\n')
(OUT/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts))
(OUT/'verification.json').write_text(json.dumps({'at':report['at'],'cases':36,'families':7,'fixtures_sha256':{str(p):sha(p) for p in folder.iterdir()},'authoring_receipts':len(receipts),'actual_model_calls':0,'candidate_gate':False},indent=2)+'\n')
print(json.dumps({'cases':len(cases),'receipts':len(receipts),'model_calls':0}))

