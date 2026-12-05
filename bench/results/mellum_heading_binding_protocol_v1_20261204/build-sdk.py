from pathlib import Path
out=Path('bench/results/mellum_heading_private_sdk_v1_20261204')
s=Path('bench/results/mellum_plain_list_sdk_v2_20261204/scripted-sdk.py').read_text().replace('incise-mellum-plain-list-sdk-v2','incise-mellum-heading-private-sdk-v1').replace('candidate=root',"candidate=Path('/private/tmp/incise-mellum-heading-candidate-v1')")
marker="installed=read("
new="""c={**cases['study-rename'],'id':'literal-path-title','instruction':'Rename "Rain monitoring" to "Field station > Research > Rainfall survey".'}
c['expected_operations']=[{'operation':'section-rename','arguments':{'section':'Field station > Research > Rain monitoring','heading':'Field station > Research > Rainfall survey'}}]
wanted,error=apply_op(Path(c['fixture']).read_text(),'section-rename',c['expected_operations'][0]['arguments']);assert error is None
c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[c['id']]=c
"""
s=s.replace(marker,new+marker,1)
insert="""    {'id':'owned-rename','case':'study-rename','calls':[('section_rename_target',{})]},
    {'id':'rename-leak-refused','case':'study-rename','prompt':'Use Rainfall survey as the replacement title for Rain monitoring. Keep its contents.','calls':[('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Field station > Research > Rainfall survey'})]},
    {'id':'rename-path-retry','case':'study-rename','prompt':'Use Rainfall survey as the replacement title for Rain monitoring. Keep its contents.','calls':[('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Field station > Research > Rainfall survey'}),('section_rename',{'section':{'heading':'Field station > Research > Rain monitoring'},'new_heading':'Rainfall survey'})]},
    {'id':'owned-literal-ancestry-title','case':'literal-path-title','calls':[('section_rename_target',{})]},
    {'id':'extra-rename-step','case':'study-rename','suffix':' Then read Duty roster.','calls':[('md_outline',{})]},
    {'id':'owned-relative-level','case':'audit-level','calls':[('section_set_level_target',{})]},
    {'id':'extra-level-branch','case':'audit-level','extra_branch':True,'calls':[('md_outline',{})]},
    {'id':'extra-level-mismatch','case':'audit-level','prompt':'Change Audit and its Readout subtree upward by one heading level, making Audit level 3. Keep all text.','calls':[('md_outline',{})]},
    {'id':'extra-level-overflow','case':'audit-level','prompt':'Change Audit and its Readout subtree downward by one heading level, making Audit level 6. Keep all text.','calls':[('md_outline',{})]},
"""
s=s.replace("    {'id':'other-model'",insert+"    {'id':'other-model'",1)
s=s.replace("'owned-relative-ordered'] else", "'owned-relative-ordered','owned-rename','owned-literal-ancestry-title','owned-relative-level'] else")
s=s.replace("'explicit-task-plain','compound-add-remove']:","'explicit-task-plain','compound-add-remove','owned-rename','owned-literal-ancestry-title','owned-relative-level','rename-path-retry']:",1)
s=s.replace("'owned-two-cells','owned-relative-ordered']:","'owned-two-cells','owned-relative-ordered','owned-rename','owned-literal-ancestry-title','owned-relative-level']:")
s=s.replace("        state.update(spec=spec,index=0,case=case,file=file);", """        if spec.get('extra_branch'):
            outline=json.loads(subprocess.check_output([old['binary'],'outline',str(file),'--json'],text=True))
            changed=json.loads(subprocess.check_output([old['binary'],'section-insert',str(file),'--args',json.dumps({'section':'Field station > Research > Rain monitoring > References > Audit','position':'last-child','heading':'Other','body':'Keep this branch.'}),'--if-match',outline['hash'],'--json'],text=True))
            checked=json.loads(subprocess.check_output([old['binary'],'check',str(file),'--json'],text=True));assert checked['hash']==changed['hash']==sha(file)
            before=file.read_bytes();(out/(spec['id']+'-bootstrap.json')).write_text(json.dumps({'reader':outline,'edit':changed,'check':checked},indent=2)+'\\n')
        state.update(spec=spec,index=0,case=case,file=file);""")
s=s.replace("        if spec['id'].startswith('owned-'):","""        if spec['id'] in ['rename-leak-refused','rename-path-retry']:
            assert result['tool_results'][0]['is_error'] and 'ancestor address' in str(result['tool_results'][0].get('content'))
        if spec['id'].startswith('owned-'):""",1)
(out/'scripted-sdk.py').write_text(s)
