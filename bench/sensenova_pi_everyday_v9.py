"""Native candidate controller requiring exact-ID auto workflow framing."""
import sensenova_pi_everyday_v7 as controller
from sensenova_pi_inspection_v2 import build_plugin
from sensenova_hermes_family_v1 import request_family

controller.build_plugin=build_plugin
original_menu_check=controller.missing_direct_tools


def missing_direct_tools(payload,required):
    missing=original_menu_check(payload,required)
    messages=payload.get('messages') or []
    marker='Use Incise for Markdown structures. Incise performs structural inspection before its edits and attaches an input-hash receipt;'
    if not messages or messages[0].get('role')!='system' or str(messages[0].get('content','')).count(marker)!=1:
        missing.append('one exact-ID SenseNova workflow guidance block')
    for message in reversed(messages):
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
