from pathlib import Path
out=Path('bench/results/mellum_stale_read_private_sdk_v1_20261204');out.mkdir()
s=Path('bench/results/mellum_owned_text_private_sdk_v4_20261204/scripted-sdk.py').read_text().replace('incise-mellum-owned-text-sdk-v4','incise-mellum-stale-read-sdk-v1').replace('/private/tmp/incise-mellum-owned-text-candidate-v1','/private/tmp/incise-mellum-stale-read-candidate-v1')
s=s.replace("    {'id':'other-model'", """    {'id':'compound-stale-recover','case':'meal-two-fields','recover_compound':True,'calls':[('table_get',{'table':{'heading':'Kitchen notebook > Meal plan'}}),('table_update_cell',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Cook','value':'Mika'}),('read',{}),('table_update_cell',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Portions','value':'5'})]},
    {'id':'other-model'""")
s=s.replace("            if spec.get('batch') and index==1:", """            if spec.get('recover_compound') and index==1:
                extra={'path':state['case']['fixture'],'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Meal':'Lentil stew'},'column':'Portions','value':'5'}
                message['tool_calls'].append({'index':1,'id':'scripted-compound-second','type':'function','function':{'name':'table_update_cell','arguments':json.dumps(extra)}})
            if spec.get('batch') and index==1:""")
s=s.replace("'owned-body','owned-ordered-insert']:", "'owned-body','owned-ordered-insert','compound-stale-recover']:",1)
s=s.replace("        if spec['id'].startswith('owned-'):", """        if spec['id']!='other-model':assert all(q['payload'].get('parallel_tool_calls') is False for q in responses)
        else:assert 'parallel_tool_calls' not in responses[0]['payload']
        if spec['id'] in ['stale-refused','batch-stale','compound-stale-recover']:
            assert responses[2]['payload']['tool_choice']=={'type':'function','function':{'name':'read'}}
        if spec['id']=='compound-stale-recover':
            assert responses[3]['payload'].get('tool_choice','auto')=='auto'
            assert any(t.get('is_error') and 'bytes changed' in str(t.get('content')) for t in result['tool_results'])
        if spec['id'].startswith('owned-'):""")
(out/'scripted-sdk.py').write_text(s)
