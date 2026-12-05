from pathlib import Path
out=Path('bench/results/mellum_plain_list_sdk_v1_20261204')
s=Path('bench/results/mellum_owned_cells_sdk_v1_20261204/scripted-sdk.py').read_text().replace('incise-mellum-owned-cells-sdk-v1','incise-mellum-plain-list-sdk-v1')
s=s.replace("installed=read(","old['binary_sha256']=sha(old['binary']);assert old['binary_sha256']=='bc263b6d3266999f922d4e3a6cd2ab4f3160f2f4ba093152982d77089fa8cb11'\ncases.update({c['id']:c for c in read('bench/synthetic/mellum-kb-independent8-v1-20261204/cases.json')['cases']})\nfrom incise_ops import apply_op\nfor name,instruction,ops in [('explicit-task-plain','Add Wait as an unchecked task after Measure in Sampling sequence.',[{'operation':'list-add-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'text':'Wait','after':'Measure','checked':False}}]),('compound-add-remove','Insert Wait after Measure in Sampling sequence,then remove Connect.',[{'operation':'list-add-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'text':'Wait','after':'Measure'}},{'operation':'list-remove-item','arguments':{'list':{'heading':'Field station > Sampling sequence','ordinal':0},'match':'Connect'}}])]:\n c={**cases['sequence-insert'],'id':name,'instruction':instruction,'expected_operations':ops};wanted=Path(c['fixture']).read_text()\n for op in ops:\n  wanted,error=apply_op(wanted,op['operation'],op['arguments']);assert error is None\n c['expected_sha256']=hashlib.sha256(wanted.encode()).hexdigest();cases[name]=c\ninstalled=read(",1)
insert="""    {'id':'owned-relative-ordered','case':'sequence-insert','calls':[('list_append_target',{})]},
    {'id':'plain-checkbox-refused','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False})]},
    {'id':'plain-checkbox-quoted-refused','case':'sequence-insert','prompt':'Insert "task" after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'task','after':'Measure','checked':False})]},
    {'id':'plain-checkbox-retry','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False}),('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'})]},
    {'id':'plain-insertion-undo','case':'sequence-insert','prompt':'Insert Wait after Measure in Sampling sequence.','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'}),('list_remove_item',{'list':{'heading':'Field station > Sampling sequence'},'match':'Wait'})]},
    {'id':'extra-ordered-checkbox','case':'prep-add','prompt':'Insert Wait immediately after Start timer in Cooking prep and renumber the following entries consecutively. Preserve the starting number and marker style.','calls':[('md_lists',{})]},
    {'id':'explicit-task-plain','case':'explicit-task-plain','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure','checked':False})]},
    {'id':'compound-add-remove','case':'compound-add-remove','calls':[('list_add_item',{'list':{'heading':'Field station > Sampling sequence'},'text':'Wait','after':'Measure'}),('md_lists',{}),('list_remove_item',{'list':{'heading':'Field station > Sampling sequence'},'match':'Connect'})]},
"""
s=s.replace("    {'id':'other-model'",insert+"    {'id':'other-model'",1)
s=s.replace("'owned-two-cells'] else", "'owned-two-cells','owned-relative-ordered'] else")
s=s.replace("'owned-two-cells','compound-stale-recover']:","'owned-two-cells','compound-stale-recover','owned-relative-ordered','plain-checkbox-retry','plain-insertion-undo','explicit-task-plain','compound-add-remove']:")
s=s.replace("'owned-ordered-insert','owned-two-cells']:","'owned-ordered-insert','owned-two-cells','owned-relative-ordered']:")
s=s.replace("        if spec['id'].startswith('owned-'):","""        if spec['id'].startswith('plain-checkbox-'):
            assert result['tool_results'][0]['is_error']
            assert 'plain list' in str(result['tool_results'][0].get('content'))
        if spec['id']=='plain-insertion-undo':
            assert result['tool_results'][1]['is_error'] and 'does not request removing' in str(result['tool_results'][1].get('content'))
        if spec['id'] in ['explicit-task-plain','compound-add-remove']:
            assert not any(t.get('is_error') for t in result['tool_results'])
        if spec['id'].startswith('owned-'):""",1)
(out/'scripted-sdk.py').write_text(s)
