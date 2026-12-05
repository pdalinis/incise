from pathlib import Path
out=Path('bench/results/mellum_named_recovery_private_sdk_v1_20261204');out.mkdir()
s=Path('bench/results/mellum_named_context_v5_20261204/scripted-sdk.py').read_text().replace('incise-mellum-named-sdk-v5','incise-mellum-named-recovery-sdk-v1')
s=s.replace("root=Path.cwd();out=Path(__file__).resolve().parent", "root=Path.cwd();out=Path(__file__).resolve().parent;candidate=Path('/private/tmp/incise-mellum-named-recovery-candidate-v1')")
s=s.replace("root/'plugins/pi/extension/index.ts'", "candidate/'plugins/pi/extension/index.ts'")
s=s.replace("[*Path('plugins/pi/extension').glob('*.ts'),Path('bench/mellum_kb_pi_v7.py')]", "[*(candidate/'plugins/pi/extension').glob('*.ts'),Path('bench/mellum_kb_pi_v7.py')]")
s=s.replace("            assert 'host' in json.dumps(responses[0]['payload']['messages']).lower()\n            assert 'Rinse rice' in json.dumps(responses[0]['payload']['messages'])", "            assert 'Incise host source snapshot' not in json.dumps(responses[0]['payload']['messages'])")
s=s.replace("    {'id':'other-model'", """    {'id':'recover-list','case':'prep-remove-nested','calls':[('edit',{'edits':[{'oldText':'   1. [ ] Weigh lentils\\n','newText':''}]}),('list_remove_item',{'list':{'heading':'Kitchen notebook > Cooking prep'},'match':'Weigh lentils'})]},
    {'id':'recover-section','case':'recipe-retitle','calls':[('edit',{'edits':[{'oldText':'### Lentil stew','newText':'### Red lentil pot'}]}),('section_rename',{'section':{'heading':'Kitchen notebook > Batch cooking > Lentil stew'},'new_heading':'Red lentil pot'})]},
    {'id':'readonly-menu','case':'meal-read','calls':[('edit',{'edits':[{'oldText':'Stale soup','newText':'Unrequested'}]}),('table_get',{'table':{'heading':'Kitchen notebook > Meal plan'},'where':{'Cook':'Ari'}})]},
    {'id':'other-model'""")
s=s.replace("if spec['id'] in ['checkbox','pipe','child']:", "if spec['id'] in ['checkbox','pipe','child','recover-list','recover-section']:",1)
s=s.replace("['child','condition-true','condition-false']:", "['child','condition-true','condition-false','readonly-menu']:")
s=s.replace("        if spec['id']=='condition-true':", """        if spec['id'].startswith('recover-'):
            family='list' if spec['id']=='recover-list' else 'section'
            recovery=responses[1]['payload']
            assert recovery['tool_choice']=='required'
            assert all(t['function']['name'].startswith(family+'_') for t in recovery['tools'])
            assert responses[2]['payload'].get('tool_choice','auto')=='auto'
            assert result['tool_results'][0]['is_error']
        if spec['id']=='readonly-menu':
            assert all(t['function']['name'] in ['read','edit','write','md_lists','md_outline','md_tables','table_get','list_get'] for t in responses[0]['payload']['tools'])
            assert all(q['payload'].get('tool_choice','auto')=='auto' for q in responses)
            assert result['tool_results'][0]['is_error']
        if spec['id']=='condition-true':""")
(out/'scripted-sdk.py').write_text(s)
