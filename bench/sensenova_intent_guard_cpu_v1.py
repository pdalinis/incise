"""CPU-only malformed-value call, followed by the unchanged ideal dispatch."""
import copy
import json
from sensenova_intent_values_v1 import typed_assignments


def actions(base,step,project,probe=False):
    result=base(step,project,probe)
    assignments=typed_assignments(step['prompt'])
    if assignments:
        for index,call in enumerate(result):
            args=call.get('arguments',{})
            if call['name']=='frontmatter_edit' and args.get('action')=='set' and isinstance(args.get('value'),str) and args.get('key') in assignments:
                bad=copy.deepcopy(call);bad['arguments']['value']=json.dumps(args['value'])
                result.insert(index,bad);break
    return result
