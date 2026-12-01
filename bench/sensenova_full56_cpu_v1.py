"""Scripted native dispatch for frozen public tasks, never model accuracy."""
import copy


def actions(base, step, project, probe=False):
    if 'cpu_calls' not in step:
        return base(step, project, probe)
    result=base({**step,'operations':[]},project,probe)
    family=step.get('public_family','').split('-')[0]
    reader={'table':'md_tables','list':'md_lists','section':'md_outline'}.get(family)
    if reader:result.append({'name':reader,'arguments':{'path':str(project/step['inspect'])}})
    for item in step['cpu_calls']:
        item=copy.deepcopy(item)
        item['arguments']['path']=str(project/step['inspect'])
        item['arguments'].pop('file',None)
        result.append(item)
    return result
