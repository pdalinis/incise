"""Ordinary SDK canaries with scripted HTTP responses; no real model calls."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import datetime,hashlib,json,os,shutil,subprocess,sys,threading
sys.path.insert(0,'bench')
import mellum_kb_pi_v8 as controller
from mellum_check_receipt_v1 import check_receipt
root=Path.cwd();out=Path(__file__).resolve().parent;candidate=Path('/private/tmp/incise-dev-preview-installed-source-20261205')
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
old=read('bench/mellum_pi_kb_independent7_v51_20261204_plan.json');old['binary']='/private/tmp/incise-dev-preview-installed-pi-8e5ix_s7/node_modules/@pdalinis/pi-incise-darwin-arm64/bin/incise';cases={c['id']:c for c in read(old['cases'])['cases']}
old['binary_sha256']=sha(old['binary']);assert old['binary_sha256']=='7575607b119fc3c3aa8ba886749e4f3138954b8b3e38a0e97b214d06637dde92'
cases.update({c['id']:c for c in read('bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json')['cases']})
from incise_ops import apply_op
for name,instruction,ops in [('explicit-task-plain','Add Wait as an unchecked task after Measure in Sampling sequence.',[{'operation':'list-add-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'text':'Wait','after':'Measure','checked':False}}]),('compound-add-remove','Insert Wait after Measure in Sampling sequence,then remove Connect.',[{'operation':'list-add-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'text':'Wait','after':'Measure'}},{'operation':'list-remove-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'match':'Connect'}}])]:
 c={**cases['sequence-insert'],'id':name,'instruction':instruction,'expected_operations':ops};wanted=Path(c['fixture']).read_text()
 for op in ops:
  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None
 c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[name]=c
c={**cases['study-rename'],'id':'literal-path-title','instruction':'Rename "Rain monitoring" to "Field station > Research > Rainfall survey".'}
c['expected_operations']=[{'operation':'section-rename','arguments':{'section':'Field station > Research > Rain monitoring','heading':'Field station > Research > Rainfall survey'}}]
wanted,error=apply_op(Path(c['fixture']).read_text(),'section-rename',c['expected_operations'][0]['arguments']);assert error is None
c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[c['id']]=c
for name,targets,texts in [('quoted-paragraph-pair',['Supply run','Observation index'],['Crate, and labels packed.','Links and notes checked.']),('same-section-paragraph-pair',['Supply run','Supply run'],['Crate packed.','Links checked.'])]:
 c={**cases['two-paragraphs'],'id':name,'instruction':'Append '+json.dumps(texts[0])+' as a new paragraph to '+targets[0]+', and append '+json.dumps(texts[1])+' as a new paragraph to '+targets[1]+'.'}
 c['expected_operations']=[{'operation':'section-append','arguments':{'section':'Field station > '+target,'text':text}} for target,text in zip(targets,texts)]
 wanted=Path(c['fixture']).read_text()
 for op in c['expected_operations']:
  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None
 c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[name]=c
for name,target,text,instruction in [
 ('scope-fullpath-single','Field station > Supply run','Crate packed.','Put a separate paragraph reading "Crate packed." at the end of "Field station > Supply run".'),
 ('scope-quoted-data','Field station > Observation index','Go to Supply run.','Put a separate paragraph reading "Go to Supply run." at the end of Observation index.')]:
 c={**cases['two-paragraphs'],'id':name,'instruction':instruction,'expected_operations':[{'operation':'section-append','arguments':{'section':target,'text':text}}]}
 wanted,error=apply_op(Path(c['fixture']).read_text(),'section-append',c['expected_operations'][0]['arguments']);assert error is None
 c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[name]=c
newcases={c['id']:c for c in read('bench/synthetic/mellum-kb-independent10-v1-20261204/cases.json')['cases']}
def intent_case(name,base,prompt,ops):
 c={**newcases[base],'id':name,'instruction':prompt,'expected_operations':ops};wanted=Path(c['fixture']).read_text()
 for o in ops:
  wanted,error=apply_op(wanted,o['operation'],o['arguments']);assert error is None
 c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[name]=c
intent_case('intent-clear','loan-reopen',newcases['loan-reopen']['instruction'],[])
intent_case('intent-explicit-uncheck','loan-reopen','Reopen Label folder in Loan checklist. Keep the separately listed Label folder in Return checklist completed.',newcases['loan-reopen']['expected_operations'])
intent_case('intent-explicit-remove','loan-reopen','Clear Label folder by deleting its item from Loan checklist. Keep Return checklist unchanged.',[{'operation':'list-remove-item','arguments':{'list':{'heading':'Field library > Loan checklist','ordinal':0},'match':'Label folder'}}])
intent_case('intent-preserve-labels','queue-remove','Remove Locate from Transfer stages. Preserve the spelling and existing numbers of the surviving entries.',[])
intent_case('intent-renumber','queue-remove',newcases['queue-remove']['instruction'],newcases['queue-remove']['expected_operations'])
intent_case('intent-state-wrong-delete','loan-reopen','Clear the checkbox on Label folder in Loan checklist; also inspect Return checklist.',[])
installed=read('bench/results/mellum_developer_preview_release_v1_20261205/pi-package-proof.json')
work=Path('/private/tmp/incise-dev-preview-installed-sdk-20261205');work.mkdir();(work/'extension').mkdir()
shutil.copyfile(root/'plugins/pi/package.json',work/'package.json')
entry=work/'extension/entry.ts';entry.write_text('import incise from '+json.dumps(str(candidate/'plugins/pi/extension/index.ts'))+';\n'
    +'import readGuard from '+json.dumps(str(root/'bench/sensenova_read_guard.mjs'))+';\n'
    +'export default async function(pi) { await incise(pi); await readGuard(pi); }\n')
wrapper=work/'incise';shutil.copyfile(root/old['cli_observer'],wrapper);wrapper.chmod(0o755)
tools=list(dict.fromkeys(controller.previous.execution.base.host.ALL_TOOLS+['section_delete_target','table_add_row_target',
    'table_delete_row_target','table_update_cell_target','read','edit','write','list_readback_target','condition_result_target',
    'approval_request_target','section_clarification_target','list_inspection_target','frontmatter_set']))
source_inputs={str(p):sha(p) for p in [*(candidate/'plugins/pi/extension').glob('*.ts'),Path('bench/mellum_kb_pi_v8.py')]}
(out/'source-before.json').write_text(json.dumps(source_inputs,indent=2)+'\n')
specs=[
    {'id':'checkbox','case':'prep-clear','calls':[('md_lists',{}),('list_set_checked',{
        'list':{'heading':'Kitchen notebook > Cooking prep','ordinal':0},'match':'Rinse rice','checked':False})]},
    {'id':'pipe','case':'meal-pipe-name','calls':[('md_tables',{}),('table_update_cell',{
        'table':{'heading':'Kitchen notebook > Meal plan','ordinal':0},'where':{'Meal':'Lunch \\| Supper'},'column':'Cook','value':'Mika'})]},
    {'id':'child','case':'recipe-child','calls':[('md_outline',{}),('section_insert',{
        'section':{'heading':'Kitchen notebook > Batch cooking > Lentil stew'},'position':'last-child',
        'new_heading':'Storage','body':'Cool before freezing.'})]},
    {'id':'rewrite-refused','case':'prep-remove-nested','calls':[('section_replace_body',{
        'section':{'heading':'Kitchen notebook > Cooking prep'},'text':'## Cooking prep\n\n1. [ ] Prepare kitchen','overwrite':True})]},
    {'id':'stale-refused','case':'prep-clear','concurrent_update':True,'calls':[('md_lists',{}),('list_set_checked',{
        'list':{'heading':'Kitchen notebook > Cooking prep'},'match':'Rinse rice','checked':False})]},
    {'id':'batch-stale','case':'prep-clear','batch':True,'calls':[('md_lists',{}),('list_set_checked',{
        'list':{'heading':'Kitchen notebook > Cooking prep'},'match':'Rinse rice','checked':False})]},
    {'id':'condition-true','case':'present-child-condition','calls':[('section_append_target',{})]},
    {'id':'condition-false','case':'missing-condition','prompt': 'Assuming that NotHere remains a child of Lentil stew, append "Checked." to Lentil stew. Otherwise leave the file unchanged.', 'calls':[('edit',{'edits':[{'oldText':'Kitchen notebook','newText':'Unrequested notebook'}]})]},
    {'id':'item-payload','case':'stages-insert','prompt':'Place Rest between Bake and Cool in Cooking stages.','calls':[('list_add_item',{'list':{'heading':'Kitchen notebook > Cooking stages'},'text':'1. Setup\n2. Rest\n3. Bake'})]},
    {'id':'wrong-operation','case':'prep-clear','calls':[('list_add_item',{'list':{'heading':'Kitchen notebook > Cooking prep'},'text':'Rinse rice','checked':False})]},
    {'id':'recover-list','case':'prep-remove-nested','calls':[('edit',{'edits':[{'oldText':'   1. [ ] Weigh lentils\n','newText':''}]}),('list_remove_item',{'list':{'heading':'Kitchen notebook > Cooking prep'},'match':'Weigh lentils'})]},
    {'id':'recover-section','case':'recipe-retitle','calls':[('edit',{'edits':[{'oldText':'### Lentil stew','newText':'### Red lentil pot'}]}),('section_rename',{'section':{'heading':'Kitchen notebook > Batch cooking > Lentil stew'},'new_heading':'Red lentil pot'})]},
    {'id':'readonly-menu','case':'meal-read','calls':[('edit',{'edits':[{'oldText':'Stale soup','newText':'Unrequested'}]}),('table_get',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Cook':'Ari'}})]},
    {'id':'owned-row','case':'meal-new','calls':[('table_add_row_target',{})]},
    {'id':'owned-append','case':'market-append','calls':[('section_append_target',{})]},
    {'id':'owned-body','case':'recipe-body','calls':[('section_replace_target',{})]},
    {'id':'extra-row-step','case':'meal-new','suffix':' Then delete Market trip.','calls':[('md_tables',{})]},
    {'id':'extra-body-step','case':'recipe-body','suffix':' Then read Cooks.','calls':[('md_outline',{})]},
    {'id':'owned-ordered-insert','case':'stages-insert','calls':[('list_append_target',{})]},
    {'id':'extra-nested-insert','case':'prep-add','prompt':'Place Rest between Weigh lentils and Rinse rice in Cooking prep, with consecutive numbers afterward.','calls':[('md_lists',{})]},
    {'id':'compound-stale-recover','case':'meal-two-fields','prompt':'For Lentil stew in Meal plan, update Cook to Mika and Portions to 5.','recover_compound':True,'calls':[('table_get',{'table':{'heading':'Kitchen notebook > Meal plan'}}),('table_update_cell',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Cook','value':'Mika'}),('read',{}),('table_update_cell',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Portions','value':'5'})]},
    {'id':'owned-two-cells','case':'meal-two-fields','calls':[('literal_compound_target',{})]},
    {'id':'extra-cell-step','case':'meal-two-fields','suffix':' Then read Cooks.','calls':[('md_tables',{})]},
    {'id':'owned-relative-ordered','case':'sequence-insert','calls':[('list_append_target',{})]},
    {'id':'plain-checkbox-refused','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False})]},
    {'id':'plain-checkbox-quoted-refused','case':'sequence-insert','prompt':'Insert "task" after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'task','after':'Measure','checked':False})]},
    {'id':'plain-checkbox-retry','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False}),('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'})]},
    {'id':'plain-insertion-undo','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'}),('list_remove_item',{'list':{'heading':'Field station > Sampling sequence'},'match':'Wait'})]},
    {'id':'extra-ordered-checkbox','case':'prep-add','prompt':'Insert Wait immediately after Start timer in Cooking prep and renumber the following entries consecutively. Preserve the starting number and marker style.','calls':[('md_lists',{})]},
    {'id':'explicit-task-plain','case':'explicit-task-plain','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False})]},
    {'id':'compound-add-remove','case':'compound-add-remove','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'}),('md_lists',{}),('list_remove_item',{'list':{'heading':'Field station > Sampling sequence'},'match':'Connect'})]},
    {'id':'owned-rename','case':'study-rename','calls':[('section_rename_target',{})]},
    {'id':'rename-leak-refused','case':'study-rename','prompt':'Use Rainfall survey as the replacement title for Rain monitoring. Keep its contents.','calls':[('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Field station > Research > Rainfall survey'})]},
    {'id':'rename-path-retry','case':'study-rename','prompt':'Use Rainfall survey as the replacement title for Rain monitoring. Keep its contents.','calls':[('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Field station > Research > Rainfall survey'}),('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Rainfall survey'})]},
    {'id':'owned-literal-ancestry-title','case':'literal-path-title','calls':[('section_rename_target',{})]},
    {'id':'extra-rename-step','case':'study-rename','suffix':' Then read Duty roster.','calls':[('md_outline',{})]},
    {'id':'owned-relative-level','case':'audit-level','calls':[('section_set_level_target',{})]},
    {'id':'extra-level-branch','case':'audit-level','extra_branch':True,'calls':[('md_outline',{})]},
    {'id':'extra-level-mismatch','case':'audit-level','prompt':'Change Audit and its Readout subtree upward by one heading level, making Audit level 3. Keep all text.','calls':[('md_outline',{})]},
    {'id':'extra-level-overflow','case':'audit-level','prompt':'Change Audit and its Readout subtree downward by one heading level, making Audit level 6. Keep all text.','calls':[('md_outline',{})]},
    {'id':'owned-protected-leaf','case':'archive-leaf','calls':[('section_delete_target',{})]},
    {'id':'delete-parent-refused','case':'archive-leaf','prompt':'Delete Archive shelf > Spare slip. Preserve its parent section introduction.','calls':[('section_delete',{'section':{'heading':'Field station > Archive shelf'},'subtree':True})]},
    {'id':'delete-target-retry','case':'archive-leaf','prompt':'Delete Archive shelf > Spare slip. Preserve its parent section introduction.','calls':[('section_delete',{'section':{'heading':'Field station > Archive shelf'},'subtree':True}),('section_delete',{'section':{'heading':'Field station > Archive shelf > Spare slip'},'subtree':False})]},
    {'id':'extra-protected-leaf-step','case':'archive-leaf','suffix':' Then read Duty roster.','calls':[('md_outline',{})]},
    {'id':'extra-protected-nonleaf','case':'archive-leaf','prompt':'Delete Archive shelf. Retain the Field station heading and its introductory paragraph.','calls':[('md_outline',{})]},
    {'id':'fallback-level-receipt','case':'audit-level','prompt':'Adjust this section hierarchy so Audit is level 4 and shift descendants together.','calls':[('section_set_level',{'section':{'heading':'Field station > Research > Rain monitoring > References > Audit'},'level':4,'subtree':True})]},
    {'id':'owned-paragraph-pair','case':'two-paragraphs','calls':[('literal_compound_target',{})]},
    {'id':'owned-quoted-paragraph-pair','case':'quoted-paragraph-pair','calls':[('literal_compound_target',{})]},
    {'id':'owned-same-section-paragraph-pair','case':'same-section-paragraph-pair','calls':[('literal_compound_target',{})]},
    {'id':'extra-paragraph-pair-step','case':'two-paragraphs','suffix':' Then read Duty roster.','calls':[('md_outline',{})]},
    {'id':'extra-paragraph-pair-condition','case':'two-paragraphs','prompt':'If approved, append "Crate packed." as a new paragraph to Supply run, and append "Links checked." as a new paragraph to Observation index.','calls':[('md_outline',{})]},
    {'id':'fallback-paragraph-pair','case':'two-paragraphs','prompt':'Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.','calls':[('section_append',{'section':{'heading':'Field station > Supply run'},'text':'Crate packed.'}),('section_append',{'section':{'heading':'Field station > Observation index'},'text':'Links checked.'})]},
    {'id':'other-model' ,'case':'prep-clear','model':'unrelated-model','prompt':'Inspect the document structure only.',
        'calls':[('md_lists',{})]},
]
specs.extend([
 {'id':'provided-paragraph-true','assert_as':'condition-true','case':'child-condition','calls':[('section_append_target',{})]},
 {'id':'provided-paragraph-false','assert_as':'condition-false','case':'child-condition','prompt':'Provided Missing is a direct child of Rain monitoring, append "Instructions reviewed." as a paragraph to Rain monitoring itself. Otherwise make no changes.','calls':[('edit',{'edits':[{'oldText':'Field station','newText':'Wrong station'}]})]},
 {'id':'provided-extra-condition','assert_as':'unknown-condition','case':'child-condition','prompt':'Provided References is a direct child of Rain monitoring and approval is granted, append "Instructions reviewed." as a paragraph to Rain monitoring itself. Otherwise make no changes.','calls':[('edit',{'edits':[{'oldText':'Field station','newText':'Wrong station'}]})]},
])
specs.extend([
 {'id':'append-scope-refused','case':'two-paragraphs','prompt':'Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.','calls':[('section_append',{'section':{'heading':'Field station'},'text':'\nCrate packed.'})]},
 {'id':'append-scope-retry','case':'two-paragraphs','prompt':'Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.','calls':[('section_append',{'section':{'heading':'Field station'},'text':'\nCrate packed.'}),('section_append',{'section':{'heading':'Supply run'},'text':'Crate packed.'}),('section_append',{'section':{'heading':'Observation index'},'text':'Links checked.'})]},
 {'id':'append-scope-quoted-data','case':'scope-quoted-data','calls':[('section_append',{'section':{'heading':'Observation index'},'text':'Go to Supply run.'})]},
 {'id':'append-scope-fullpath','case':'scope-fullpath-single','calls':[('section_append',{'section':{'heading':'Field station'},'text':'Crate packed.'}),('section_append',{'section':{'heading':'Field station > Supply run'},'text':'Crate packed.'})]},
])
specs.append({'id':'missing-fragment-recovery','case':'two-paragraphs','prompt':'Put a separate paragraph reading "Crate packed." at the end of Supply run. Then put a separate paragraph reading "Links checked." at the end of Observation index.','calls':[('edit',{'edits':[{'oldText':'Missing old paragraph.','newText':'Missing old paragraph.\n\nNew paragraph.'}]}),('section_append',{'section':{'heading':'Supply run'},'text':'Crate packed.'}),('section_append',{'section':{'heading':'Observation index'},'text':'Links checked.'})]})
specs.extend([
 {'id':'intent-clear-delete-refused','case':'intent-clear','calls':[('list_remove_item',{'list':{'heading':'Field library > Loan checklist'},'match':'Label folder'})]},
 {'id':'intent-clear-toggle-refused','case':'intent-clear','calls':[('list_set_checked',{'list':{'heading':'Field library > Loan checklist'},'match':'Label folder','checked':False})]},
 {'id':'intent-explicit-uncheck','case':'intent-explicit-uncheck','calls':[('list_set_checked',{'list':{'heading':'Field library > Loan checklist'},'match':'Label folder','checked':False})]},
 {'id':'intent-explicit-remove','case':'intent-explicit-remove','calls':[('list_remove_item',{'list':{'heading':'Field library > Loan checklist'},'match':'Label folder'})]},
 {'id':'intent-preserve-labels-refused','case':'intent-preserve-labels','calls':[('list_remove_item',{'list':{'heading':'Digitisation queue > Transfer stages'},'match':'Locate'})]},
 {'id':'intent-renumber','case':'intent-renumber','calls':[('list_remove_item',{'list':{'heading':'Digitisation queue > Transfer stages'},'match':'Locate'})]},
 {'id':'intent-state-wrong-delete','case':'intent-state-wrong-delete','calls':[('list_remove_item',{'list':{'heading':'Field library > Loan checklist'},'match':'Label folder'})]},
])
cases['plain-word-placement']=newcases['queue-insert']
specs.append({'id':'plain-word-placement','case':'plain-word-placement','calls':[('list_remove_item',{'list':{'heading':'Digitisation queue > Transfer stages','ordinal':0},'match':'Store'}),('list_add_item',{'list':{'heading':'Digitisation queue > Transfer stages','ordinal':0},'text':'Check','after':'Scan'})]})
state={};packets=[]
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        index=state['index'];state['index']+=1;spec=state['spec']
        packets.append({'variant':spec['id'],'index':index,'payload':payload})
        if index<len(spec['calls']):
            name,args=spec['calls'][index];args=args if name.endswith('_target') else {'path':state['case']['fixture'],**args}
            names=[t['function']['name'] for t in payload.get('tools',[])];assert name in names,(spec['id'],name,names)
            if spec.get('concurrent_update') and index==1:
                with state['file'].open('ab') as stream:stream.write(b'\nConcurrent update.\n')
            message={'role':'assistant','content':None,'tool_calls':[{'index':0,'id':f'scripted-{index}','type':'function',
                'function':{'name':name,'arguments':json.dumps(args)}}]};finish='tool_calls'
            if spec.get('recover_compound') and index==1:
                extra={'path':state['case']['fixture'],'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Portions','value':'5'}
                message['tool_calls'].append({'index':1,'id':'scripted-compound-second','type':'function','function':{'name':'table_update_cell','arguments':json.dumps(extra)}})
            if spec.get('batch') and index==1:
                extra={'path':state['case']['fixture'],'list':{'heading':'Kitchen notebook > Cooking prep'},'match':'Prepare kitchen','checked':True}
                message['tool_calls'].append({'index':1,'id':'scripted-second-batch','type':'function','function':{'name':'list_set_checked','arguments':json.dumps(extra)}})
        else:message={'role':'assistant','content':'Scripted SDK completion;not model accuracy.'};finish='stop'
        envelope={'id':'grounded-scripted','object':'chat.completion.chunk','created':0,
            'model':payload['model'],'choices':[{'index':0,'delta':message,'finish_reason':finish}]}
        body=('data: '+json.dumps(envelope)+'\n\ndata: [DONE]\n\n').encode();self.send_response(200)
        self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(body)))
        self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Provider);threading.Thread(target=server.serve_forever,daemon=True).start()
records=[]
try:
    for spec in specs:
        case=cases[spec['case']];project=work/spec['id'];file=project/case['fixture'];file.parent.mkdir(parents=True)
        before=(root/case['fixture']).read_bytes();shutil.copyfile(root/case['fixture'],file)
        if spec.get('extra_branch'):
            outline=json.loads(subprocess.check_output([old['binary'],'outline',str(file),'--json'],text=True))
            changed=json.loads(subprocess.check_output([old['binary'],'section-insert',str(file),'--args',json.dumps({'section':'Field station > Research > Rain monitoring > References > Audit','position':'last-child','heading':'Other','body':'Keep this branch.'}),'--if-match',outline['hash'],'--json'],text=True))
            checked=json.loads(subprocess.check_output([old['binary'],'check',str(file),'--json'],text=True));assert checked['hash']==changed['hash']==sha(file)
            before=file.read_bytes();(out/(spec['id']+'-bootstrap.json')).write_text(json.dumps({'reader':outline,'edit':changed,'check':checked},indent=2)+'\n')
        state.update(spec=spec,index=0,case=case,file=file);start=len(packets)
        env={**os.environ,'INCISE_BIN':str(wrapper),'INCISE_PROFILE':'safe-routed','MELLUM_REAL_INCISE':old['binary'],
            'MELLUM_CLI_TRACE':str(out/(spec['id']+'-cli.jsonl')),'MELLUM_BINARY_SHA256':old['binary_sha256'],
            'SENSENOVA_ALLOWED_READ':str(file),'MELLUM_ALLOWED_FILE':str(file)};env.pop('INCISE_MODEL_FAMILY',None)
        model={**old['model_definition'],'id':spec.get('model',old['model_definition']['id'])}
        request={'mode':'run','cwd':str(project),'agentDir':str(project/'.agent'),'extension':str(entry),
            'piSdk':installed['installed_sdk'],'endpoint':f'http://127.0.0.1:{server.server_port}/v1',
            'model':model,'thinkingLevel':'off','seed':10,'maxTurns':10,'tools':tools,
            'prompt':f"In `{case['fixture']}`: {spec.get('prompt',case['instruction'])+spec.get('suffix','')}",
            'recordActiveTools':True,'recordProviderRequests':True,'recordProviderPayloads':True}
        run=subprocess.run(['node',str(root/old['worker'])],input=json.dumps(request),capture_output=True,text=True,env=env,timeout=120)
        (out/(spec['id']+'-stdout.log')).write_text(run.stdout);(out/(spec['id']+'-stderr.log')).write_text(run.stderr)
        assert run.returncode==0,(spec['id'],run.stderr)
        lines=[s for s in run.stdout.splitlines() if s.startswith('PI_BENCH_RESULT=')];assert len(lines)==1
        result=json.loads(lines[0].split('=',1)[1]);result.update(initial_sha256=hashlib.sha256(before).hexdigest(),
            final_sha256=sha(file),final_document=file.read_text())
        result['host_inspections']=[r for r in map(json.loads,(out/(spec['id']+'-cli.jsonl')).read_text().splitlines()) if r.get('reader_report') and r.get('binary_sha256')==old['binary_sha256'] and len(r.get('argv',[]))>1 and Path(r['argv'][1]).resolve()==file.resolve()]
        responses=packets[start:];names=[t['function']['name'] for t in responses[0]['payload']['tools']]
        check_id=spec.get('assert_as',spec['id'])
        assert state['index']==(1 if check_id in ['intent-clear-delete-refused','intent-clear-toggle-refused','intent-preserve-labels-refused','condition-true','owned-row','owned-append','owned-body','owned-ordered-insert','owned-two-cells','owned-relative-ordered','owned-rename','owned-literal-ancestry-title','owned-relative-level','owned-protected-leaf','owned-paragraph-pair','owned-quoted-paragraph-pair','owned-same-section-paragraph-pair'] else len(spec['calls'])+1)
        if check_id in ['plain-word-placement','checkbox','pipe','child','recover-list','recover-section','owned-row','owned-append','owned-body','owned-ordered-insert','owned-two-cells','compound-stale-recover','owned-relative-ordered','plain-checkbox-retry','plain-insertion-undo','explicit-task-plain','compound-add-remove','owned-rename','owned-literal-ancestry-title','owned-relative-level','rename-path-retry','owned-protected-leaf','delete-target-retry','fallback-level-receipt','owned-paragraph-pair','owned-quoted-paragraph-pair','owned-same-section-paragraph-pair','fallback-paragraph-pair','append-scope-retry','append-scope-quoted-data','append-scope-fullpath','missing-fragment-recovery','intent-explicit-uncheck','intent-explicit-remove','intent-renumber']:
            assert sha(file)==case['expected_sha256'],check_id
            checked=check_receipt(result);assert checked and checked['hash']==sha(file)
        elif spec.get('batch'):
            assert sha(file)==case['expected_sha256']
            assert any(t.get('is_error') and 'bytes changed' in str(t.get('content')) for t in result['tool_results'])
        elif spec.get('concurrent_update'):
            assert file.read_bytes()==before+b'\nConcurrent update.\n'
            assert any(t.get('is_error') and 'bytes changed' in str(t.get('content')) for t in result['tool_results'])
        elif check_id!='condition-true':assert file.read_bytes()==before
        if check_id in ['fallback-paragraph-pair','append-scope-retry','missing-fragment-recovery']:
            # A new actual postwrite snapshot keeps the next ordinary append scoped.
            for packet in responses:
                app=next((t['function']['parameters'] for t in packet['payload']['tools'] if t['function']['name']=='section_append'),None)
                if app is not None:assert app['properties']['section']['properties']['heading']['enum']==['Field station > Supply run','Field station > Observation index']
        if check_id in ['intent-clear-delete-refused','intent-clear-toggle-refused','intent-preserve-labels-refused']:
            from mellum_native_receipt_v3 import native_receipt
            receipt=native_receipt(result);assert receipt and receipt['policy_route']=='intent-clarification'
            assert state['index']==1 and len(result['tool_results'])==1 and not result['tool_results'][0].get('is_error')
            assert result['tool_results'][0]['details']['mutationExecuted'] is False
        if check_id=='plain-word-placement':
            assert result['tool_results'][0]['is_error'] and 'does not request removing' in result['tool_results'][0]['content']
        if check_id=='intent-state-wrong-delete':
            assert result['tool_results'][0]['is_error'] and 'list_set_checked' in str(result['tool_results'][0]['content'])
        if check_id=='missing-fragment-recovery':
            assert result['tool_results'][0]['is_error'] and 'Markdown structure' in str(result['tool_results'][0]['content'])
            assert responses[1]['payload']['tool_choice']=='required'
            assert all(t['function']['name'].startswith('section_') for t in responses[1]['payload']['tools'])
        if check_id in ['append-scope-refused','append-scope-retry','missing-fragment-recovery','fallback-paragraph-pair']:
            schema=next(t['function']['parameters'] for t in responses[0]['payload']['tools'] if t['function']['name']=='section_append')
            assert schema['properties']['section']['properties']['heading']['enum']==['Field station > Supply run','Field station > Observation index']
        if check_id in ['append-scope-refused','append-scope-retry','append-scope-fullpath']:
            assert result['tool_results'][0]['is_error'] and 'outside the explicit section destinations' in str(result['tool_results'][0]['content'])
        if check_id=='rewrite-refused':
            assert any(t.get('is_error') and 'explicit request' in str(t.get('content')) for t in result['tool_results'])
        if check_id=='other-model':
            assert 'list_get' not in names
            schema=next(t['function']['parameters'] for t in responses[0]['payload']['tools'] if t['function']['name']=='list_edit')
            assert schema==next(s['parameters'] for s in json.loads(subprocess.check_output([old['binary'],'schema'],text=True)) if s['name']=='list_edit')
            assert not any('exact item text' in str(t.get('content')) for t in result['tool_results'])
        elif check_id not in ['child','condition-true','condition-false','readonly-menu','owned-row','owned-append','owned-body','owned-ordered-insert','owned-two-cells','owned-relative-ordered','owned-rename','owned-literal-ancestry-title','owned-relative-level','owned-protected-leaf','owned-paragraph-pair','owned-quoted-paragraph-pair','owned-same-section-paragraph-pair','extra-paragraph-pair-condition','unknown-condition']:
            assert 'list_get' in names
            assert 'list_set_checked' in names and 'list_edit' not in names
            assert 'Incise host source snapshot' not in json.dumps(responses[0]['payload']['messages'])
        if check_id!='other-model':
            assert all(q['payload'].get('parallel_tool_calls') is False for q in responses)
            assert 'at most one tool call in each assistant reply' in json.dumps(responses[0]['payload']['messages'])
        else:
            assert 'at most one tool call in each assistant reply' not in json.dumps(responses[0]['payload']['messages'])
            assert 'parallel_tool_calls' not in responses[0]['payload']
        if check_id in ['stale-refused','batch-stale','compound-stale-recover']:
            assert responses[2]['payload']['tool_choice']=={'type':'function','function':{'name':'read'}}
        if check_id=='compound-stale-recover':
            assert responses[3]['payload'].get('tool_choice','auto')=='auto'
            assert any(t.get('is_error') and 'bytes changed' in str(t.get('content')) for t in result['tool_results'])
        if check_id.startswith('plain-checkbox-'):
            assert result['tool_results'][0]['is_error']
            assert 'plain list' in str(result['tool_results'][0].get('content'))
        if check_id=='plain-insertion-undo':
            assert result['tool_results'][1]['is_error'] and 'does not request removing' in str(result['tool_results'][1].get('content'))
        if check_id in ['explicit-task-plain','compound-add-remove']:
            assert not any(t.get('is_error') for t in result['tool_results'])
        if check_id in ['rename-leak-refused','rename-path-retry']:
            assert result['tool_results'][0]['is_error'] and 'ancestor address' in str(result['tool_results'][0].get('content'))
        if check_id in ['delete-parent-refused','delete-target-retry']:
            assert result['tool_results'][0]['is_error'] and 'single explicit section path' in str(result['tool_results'][0].get('content'))
        if check_id in ['owned-relative-level','fallback-level-receipt']:
            assert 'level numbers above refer to the addressed heading' in result['tool_results'][0]['content']
            assert 'not all assigned that same level' in result['tool_results'][0]['content']
        if check_id=='extra-paragraph-pair-condition':
            assert not any(name in names for name in ['section_append','section_edit','list_add_item','table_add_row','frontmatter_set'])
        if check_id.startswith('owned-'):
            assert set(names)-{'read','edit','write'}=={spec['calls'][0][0]},names
        if check_id.startswith('extra-'):
            assert not any(name.endswith('_target') for name in names),names
        if check_id.startswith('recover-'):
            family='list' if check_id=='recover-list' else 'section'
            recovery=responses[1]['payload']
            assert recovery['tool_choice']=='required'
            assert all(t['function']['name'].startswith(family+'_') for t in recovery['tools'])
            assert responses[2]['payload'].get('tool_choice','auto')=='auto'
            assert result['tool_results'][0]['is_error']
        if check_id=='readonly-menu':
            assert all(t['function']['name'] in ['read','edit','write','md_lists','md_outline','md_tables','table_get','list_get'] for t in responses[0]['payload']['tools'])
            assert all(q['payload'].get('tool_choice','auto')=='auto' for q in responses)
            assert result['tool_results'][0]['is_error']
        if check_id=='condition-true':
            assert set(names)-{'read','edit','write'}=={'section_append_target'},names
            assert sha(file)==case['expected_sha256']
            assert check_receipt(result)['hash']==sha(file)
        if check_id=='unknown-condition':
            assert set(names)<= {'read','edit','write','table_get','md_tables','md_lists','md_outline'},names
            assert any(t.get('is_error') and 'conditional' in str(t.get('content')).lower() for t in result['tool_results'])
        if check_id=='condition-false':
            assert not set(names)-{'read','edit','write'},names
            assert any(t.get('is_error') and 'condition' in str(t.get('content')).lower() for t in result['tool_results'])
        if check_id in ['item-payload','wrong-operation']:
            assert any(t.get('is_error') for t in result['tool_results'])
        if check_id in ['checkbox','pipe','child']:
            name=spec['calls'][1][0];schema=next(t['function']['parameters'] for t in responses[1]['payload']['tools'] if t['function']['name']==name)
            assert 'Kitchen notebook' in json.dumps(schema)
            if check_id=='checkbox':assert 'Rinse rice' in json.dumps(schema)
            if check_id=='pipe':assert 'Lunch \\\\| Supper' in json.dumps(schema)
        (out/(spec['id']+'-result.json')).write_text(json.dumps(result,indent=2)+'\n')
        records.append({'id':spec['id'],'requests':state['index'],'whole_file_verified':True,'actual_final_hash':sha(file),
            'initial_tools':names,'result_sha256':sha(out/(spec['id']+'-result.json'))})
        print(spec['id'],'PASS',flush=True)
finally:
    server.shutdown();server.server_close();(out/'scripted-requests.json').write_text(json.dumps(packets,indent=2)+'\n')
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Current source plugin in ordinary actual PiSDK1.7 sessions with scripted local HTTP provider;not a newly installed archive or actual model result.',
    'source_inputs_unchanged':all(sha(p)==h for p,h in source_inputs.items()),'sdk':installed['installed_sdk'],'sdk_sessions':len(records),'actual_model_calls':0,'records':records,
    'private_root':str(work),'producer_sha256':sha(__file__),'candidate_gate':False,'release_candidate_gate':False}
assert report['source_inputs_unchanged']
with (out/'scripted-verification.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
print(json.dumps({'sdk_sessions':len(records),'actual_model_calls':0,'candidate_gate':False}))
