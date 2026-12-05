from pathlib import Path
out=Path('bench/results/mellum_owned_text_private_sdk_v1_20261204');out.mkdir()
s=Path('bench/results/mellum_named_recovery_private_sdk_v1_20261204/scripted-sdk.py').read_text().replace('incise-mellum-named-recovery-sdk-v1','incise-mellum-owned-text-sdk-v1').replace('/private/tmp/incise-mellum-named-recovery-candidate-v1','/private/tmp/incise-mellum-owned-text-candidate-v1')
s=s.replace("    {'id':'other-model'", """    {'id':'owned-row','case':'meal-new','calls':[('table_add_row_target',{})]},
    {'id':'owned-append','case':'market-append','calls':[('section_append_target',{})]},
    {'id':'owned-body','case':'recipe-body','calls':[('section_replace_body_target',{})]},
    {'id':'extra-row-step','case':'meal-new','suffix':' Then delete Market trip.','calls':[('md_tables',{})]},
    {'id':'extra-body-step','case':'recipe-body','suffix':' Then read Cooks.','calls':[('md_outline',{})]},
    {'id':'other-model'""")
s=s.replace("spec.get('prompt',case['instruction'])", "spec.get('prompt',case['instruction'])+spec.get('suffix','')")
s=s.replace("spec['id']=='condition-true' else", "spec['id'] in ['condition-true','owned-row','owned-append','owned-body'] else")
s=s.replace("['checkbox','pipe','child','recover-list','recover-section']:", "['checkbox','pipe','child','recover-list','recover-section','owned-row','owned-append','owned-body']:",1)
s=s.replace("'condition-false','readonly-menu']:", "'condition-false','readonly-menu','owned-row','owned-append','owned-body']:")
s=s.replace("        if spec['id'].startswith('recover-'):", """        if spec['id'].startswith('owned-'):
            assert set(names)-{'read','edit','write'}=={spec['calls'][0][0]},names
        if spec['id'].startswith('extra-'):
            assert not any(name.endswith('_target') for name in names),names
        if spec['id'].startswith('recover-'):""")
(out/'scripted-sdk.py').write_text(s)
