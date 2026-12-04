"""Scripted CPU counterexamples for typed values and exact item content."""
import copy
from sensenova_intent_guard_cpu_v1 import actions as typed_actions
from sensenova_intent_values_v2 import list_text


def actions(base,step,project,probe=False):
    result=typed_actions(base,step,project,probe);expected=list_text(step['prompt'])
    if expected is not None:
        for index,call in enumerate(result):
            if call['name']=='list_edit' and call.get('arguments',{}).get('action')=='add-item':
                bad=copy.deepcopy(call);bad['arguments']['text']=expected.upper() if expected!=expected.upper() else expected+'!'
                result.insert(index,bad);break
    return result
