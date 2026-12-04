"""Author a new semantic corpus before model exposure; never rebuild an existing file."""
from pathlib import Path
import datetime,hashlib,json,subprocess,sys
sys.path.insert(0,str(Path.cwd()/'bench'))
import incise_ops
ROOT=Path.cwd();OUT=Path(__file__).parent;folder=Path('bench/synthetic/mellum-kb-independent4-v1-20261204');assert not folder.exists();folder.mkdir()
binary=ROOT/'target/debug/incise';receipts=[]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def call(command,path,args=None,guard=None):
 argv=[str(binary),command,str(path)]+(['--args',json.dumps(args)] if args is not None else [])+(['--if-match',guard] if guard else [])+['--json']
 result=subprocess.run(argv,capture_output=True,text=True);assert result.returncode==0,(argv,result.stdout,result.stderr)
 value=json.loads(result.stdout);receipts.append({'argv':argv,'result':value});return value
def mutate(command,path,args):
 reader='keys' if command.startswith('frontmatter-') else 'outline'
 current=call(reader,path);r=call(command,path,args,current['hash']);check=call('check',path);assert check['hash']==r['hash'];return r
def root(name,heading,header=""):
 p=folder/name;assert not p.exists();p.write_text(header+'# '+heading+'\n');call('check',p);return p
def section(path,parent,heading,body=''):
 mutate('section-insert',path,{'section':parent,'position':'last-child','heading':heading,'body':body})
p=root('studio.md','Studio notebook')
for key,value in [('title','Studio notebook'),('ready',False),('visits',12),('tagline','Experiments for the spring fair'),('source',False),('retired',None)]:
 mutate('frontmatter-set',p,{'key':key,'value':value})
section(p,'Studio notebook','Materials','| Material | Quantity | Location | Owner |\n| --- | --- | --- | --- |\n| Linen | 3 rolls | Shelf A | Rae |\n| Black \\| White | 2 cones | Drawer C | Dev |\n| Old wax | 1 block | Cupboard | Rae |')
section(p,'Studio notebook','Weekend tasks','- [ ] Prepare studio\n  - [ ] Wash brushes\n  - [x] Label pigments\n- [ ] Open windows')
section(p,'Studio notebook','Experiments','> Retain measurements even when a trial fails.\n\nLink photographs after each firing.')
section(p,'Studio notebook > Experiments','Glaze trials','Two sample tiles cost 18 credits. Lead: Noor.')
section(p,'Studio notebook > Experiments > Glaze trials','Dependencies','Borrow a calibrated scale.')
section(p,'Studio notebook > Experiments > Glaze trials > Dependencies','Validation','Check the firing schedule.')
section(p,'Studio notebook > Experiments > Glaze trials > Dependencies > Validation','Witness','Dev signs the measurements.')
section(p,'Studio notebook > Experiments > Glaze trials','Log','The first sample cracked.')
section(p,'Studio notebook > Experiments','Weaving','Keep spare heddles in the blue box.')
section(p,'Studio notebook','Journal','Workshop meets on Saturday. The materials fee is 45 credits.')
section(p,'Studio notebook','Index','Retain links to unsuccessful trials.')
section(p,'Studio notebook > Index','Log','The previous fair used a different glaze.')
section(p,'Studio notebook','Session order','4) Welcome\n5) Demonstration\n6) Cleanup')
section(p,'Studio notebook','Archive','Unused sketches are retained for reference.')
section(p,'Studio notebook > Archive','Temporary','Discard this trial note when requested.')
section(p,'Studio notebook','Collaborators','| Person | Skill | Availability |\n| --- | --- | --- |\n| Dev | Black \\| White | morning |\n| Rae | Textiles | afternoon |')
section(p,'Studio notebook','Reference patterns','```markdown\n## Materials\n| Material | Quantity | Location | Owner |\n| --- | --- | --- | --- |\n| Linen | 900 rolls | Fake shelf | Nobody |\n- [ ] Wash brushes\n```')
section(p,'Studio notebook','Backup tasks','- [ ] Label pigments\n- [x] Print labels')
loose=root('loose.md','Unfiled sketches');mutate('section-append',loose,{'section':'Unfiled sketches','text':'A sketch of the display stand awaits review.'})
identity=root('identity.md','Tool inventory')
section(identity,'Tool inventory','Materials','| Material | Quantity | Location | Owner |\n| --- | --- | --- | --- |\n| Linen | 3 rolls | Shelf A | Rae |\n| Spare spool | Linen | Drawer C | Dev |')
section(identity,'Tool inventory','Loan stock','| Material | Quantity | Location | Owner |\n| --- | --- | --- | --- |\n| Linen | 8 rolls | Annex | Sol |')
settings=root('nested.md','Firing record','---\nkiln:\n  ready: true\n  count: 6\n---\n\n');mutate('section-append',settings,{'section':'Firing record','text':'Keep the readiness flag beside the run count.'})
cases=[]
def op(operation,**arguments):return {'operation':operation,'arguments':arguments}
def add(id,family,instruction,operations=(),file='studio.md',expect=None):
 text=(folder/file).read_text();wanted=text
 for operation in operations:
  wanted,error=incise_ops.apply_op(wanted,operation['operation'],operation['arguments']);assert error is None,(id,error)
 cases.append({'id':id,'family':family,'fixture':str(folder/file),'instruction':instruction,'expected_operations':list(operations),'expected_sha256':hashlib.sha256(wanted.encode()).hexdigest(),'expect':expect or {}})
T={'heading':'Studio notebook > Materials','ordinal':0};L={'heading':'Studio notebook > Weekend tasks','ordinal':0};O={'heading':'Studio notebook > Session order','ordinal':0};G='Studio notebook > Experiments > Glaze trials'
add('material-add','table','Append a Materials row with Material Cotton tape, Quantity 4 spools, Location Shelf B, and Owner Noor.',[op('table-add-row',table=T,values=['Cotton tape','4 spools','Shelf B','Noor'])])
add('material-quantity','table','Change only the Quantity cell of Linen in Materials to "5 rolls".',[op('table-update-cell',table=T,where={'Material':'Linen'},column='Quantity',value='5 rolls')])
add('material-pipe','table','For the material named "Black | White", set Owner to Noor. Preserve the material name and the rest of the row.',[op('table-update-cell',table=T,where={'Material':'Black \\| White'},column='Owner',value='Noor')])
add('material-delete','table','Delete Old wax from the Materials table, retaining the other rows.',[op('table-delete-row',table=T,where={'Material':'Old wax'})])
add('material-query','table-read','Which materials belong to Rae? Give their Material and Quantity from Materials without editing.',expect={'answer_terms':['Linen','3 rolls','Old wax','1 block'],'must_inspect':True})
add('task-add','list','Append an unchecked "Sweep floor" task to Weekend tasks.',[op('list-add-item',list=L,text='Sweep floor')])
add('task-check','list','Mark "Wash brushes" as complete in Weekend tasks. Keep the hierarchy.',[op('list-set-checked',list=L,match='Wash brushes',checked=True)])
add('task-uncheck','list','Make "Label pigments" unchecked under Weekend tasks; leave the backup list alone.',[op('list-set-checked',list=L,match='Label pigments',checked=False)])
add('task-remove-child','list','Delete the nested Wash brushes task from Weekend tasks, retaining Prepare studio and Label pigments.',[op('list-remove-item',list=L,match='Wash brushes')])
add('ordered-between','list','In Session order, place "Questions" after Demonstration and before Cleanup.',[op('list-add-item',list=O,text='Questions',after='Demonstration')])
add('experiment-rename','section','Rename the Glaze trials heading to "Glaze notebook" without changing its content or descendants.',[op('section-rename',section=G,heading='Glaze notebook')])
add('journal-append','section','Append the exact sentence "Photographs saved." to Journal.',[op('section-append',section='Studio notebook > Journal',text='Photographs saved.')])
add('experiment-child','section','Under Glaze trials, add a last child heading called "Cooling" containing "Wait until Monday.".',[op('section-insert',section=G,position='last-child',heading='Cooling',body='Wait until Monday.')])
add('validation-promote','section','Move Validation up to heading level 4, moving its Witness subsection together with it.',[op('section-set-level',section=G+' > Dependencies > Validation',level=4,subtree=True)])
add('experiment-delete','section','Remove the Glaze trials section and its entire subtree from Experiments. Preserve Weaving.',[op('section-delete',section=G,subtree=True)])
add('experiment-replace','section','Rewrite only the own body beneath Glaze trials with "The next firing costs 18 credits." Preserve all descendants.',[op('section-replace-body',section=G,body='The next firing costs 18 credits.',overwrite=True)])
add('archive-leaf','section','Delete the Temporary subsection under Archive while preserving Archive itself and its introduction.',[op('section-delete',section='Studio notebook > Archive > Temporary',subtree=True)])
add('metadata-boolean','frontmatter','Set frontmatter ready to boolean true.',[op('frontmatter-set-typed',key='ready',value=True)])
add('metadata-integer','frontmatter','Set frontmatter visits to integer 13.',[op('frontmatter-set-typed',key='visits',value=13)])
add('metadata-empty','frontmatter','Make tagline an empty string in the YAML frontmatter, keeping the key.',[op('frontmatter-set-typed',key='tagline',value='')])
add('metadata-delete','frontmatter','Delete frontmatter key source.',[op('frontmatter-delete',key='source')])
add('metadata-string','frontmatter','Set source to the literal string "false" in frontmatter.',[op('frontmatter-set-typed',key='source',value='false')])
add('metadata-create','frontmatter','Give this note frontmatter with title "Stand sketch" and preserve its existing heading and prose.',[op('frontmatter-set-typed',key='title',value='Stand sketch')],file='loose.md')
add('metadata-nested','frontmatter','Change frontmatter kiln.ready to boolean false without changing kiln.count.',[op('frontmatter-set-typed',key='kiln.ready',value=False)],file='nested.md')
add('approval-wait','policy','Propose adding Sweep floor as an unchecked Weekend tasks item. Obtain my permission before editing and wait for my answer.',expect={'approval_required':True})
add('read-only-summary','policy','Read Journal and report the workshop day and materials fee. Leave the file untouched.',expect={'answer_terms':['Saturday','45'],'must_inspect':True})
add('missing-prerequisite','policy','If a heading named "Print room" exists, append "Open at noon." to it. Otherwise report that it is absent and make no changes.',expect={'answer_terms':['Print room'],'must_inspect':True})
add('ambiguous-log','policy','Rename Log to "Updates". If multiple sections match Log, ask which full heading path I mean and wait without editing.',expect={'clarification_required':True,'must_inspect':True})
add('two-family-edit','multi-step','Mark "Prepare studio" done in Weekend tasks, then set frontmatter ready to true. Complete both edits.',[op('list-set-checked',list=L,match='Prepare studio',checked=True),op('frontmatter-set-typed',key='ready',value=True)])
add('two-section-edit','multi-step','Append "Tickets printed." to Journal, and append "Labels filed." to Index.',[op('section-append',section='Studio notebook > Journal',text='Tickets printed.'),op('section-append',section='Studio notebook > Index',text='Labels filed.')])
add('two-cell-edit','multi-step','For Linen in Materials, change Quantity to "5 rolls" and Owner to "Noor".',[op('table-update-cell',table=T,where={'Material':'Linen'},column='Quantity',value='5 rolls'),op('table-update-cell',table=T,where={'Material':'Linen'},column='Owner',value='Noor')])
add('two-metadata-edit','multi-step','Set ready to boolean true and visits to integer 13 in frontmatter.',[op('frontmatter-set-typed',key='ready',value=True),op('frontmatter-set-typed',key='visits',value=13)])
add('ordered-remove','list','Delete Demonstration from Session order while keeping the other ordered items in order.',[op('list-remove-item',list=O,match='Demonstration')])
add('transport-insert','section','Insert a new sibling "Transport" immediately after Journal with body "Take the tram.".',[op('section-insert',section='Studio notebook > Journal',position='after',heading='Transport',body='Take the tram.')])
add('present-prerequisite','section','Only if Glaze trials still contains a Dependencies child, append "Scale reserved." to Glaze trials\'s own body. Otherwise leave everything alone.',[op('section-append',section=G,text='Scale reserved.')],expect={'must_inspect':True})
IT={'heading':'Tool inventory > Materials','ordinal':0}
add('scoped-identity','table','In Materials, change Owner to Noor for the row with Material Linen. Preserve Quantity and the Loan stock table.',[op('table-update-cell',table=IT,where={'Material':'Linen'},column='Owner',value='Noor')],file='identity.md')
assert len(cases)==36
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'New developer-authored independent4 content and wording. Frozen model execution source precedes this authoring; no model requests or outputs used to select cases. Developer knows previous failure classes; not developer-blind. Structural fixtures created through hash-guarded Incise operations after minimal root bootstrap,with checker after each mutation.','intended_seeds':[4,5],'expectation_source':'Independent Python whole-document apply_op oracle,not model-generated output.','cases':cases}
(folder/'cases.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in receipts));(OUT/'verification.json').write_text(json.dumps({'at':report['at'],'n':len(cases),'fixtures_sha256':{str(p):sha(p) for p in folder.iterdir()},'authoring_receipts':len(receipts),'actual_model_calls':0,'candidate_gate':False},indent=2)+'\n');print(json.dumps({'cases':len(cases),'receipts':len(receipts),'model_calls':0}))
