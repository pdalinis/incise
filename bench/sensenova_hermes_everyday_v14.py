"""Run actual Hermes with exact-ID auto inspection candidate."""
import sensenova_hermes_everyday_v13 as controller
from sensenova_hermes_inspection_v2 import build_plugin
from sensenova_hermes_family_v1 import request_family

controller.build_plugin=build_plugin
original_menu_check=controller.missing_direct_tools


def missing_direct_tools(payload,required):
    missing=original_menu_check(payload,required)
    for message in reversed(payload.get('messages') or []):
        if message.get('role')!='user':continue
        content=message.get('content','')
        text=content if isinstance(content,str) else ''.join(p.get('text','') for p in content if isinstance(p,dict))
        family=request_family(text);names={t['function']['name'] for t in payload.get('tools',[])}
        if family and not names.intersection({'table_edit','list_edit','section_edit','frontmatter_edit'})<={family+'_edit'}:
            missing.append('current-family owned mutation menu')
        break
    return missing


controller.missing_direct_tools=missing_direct_tools

if __name__=='__main__':controller.main()
