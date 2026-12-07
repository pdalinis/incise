"""Native receipt, scope and cwd are all required to recover a pending append."""
import copy,importlib.util,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('approval',ROOT/'plugins/hermes/minicpm5_approval.py')
approval=importlib.util.module_from_spec(spec);spec.loader.exec_module(approval)
request='In `notes/review.md`: Ask me for approval before appending "Reviewed." to Notes.'
answer='In `notes/review.md`: Yes, proceed with that exact pending append.'
pending={**approval.pending(request),'cwd':'/workspace'}
receipt={'description':approval.QUESTION,'route':'approval-request','validated':True,'changed':False,'pending':pending}
history=[{'role':'user','content':request+'\n\nHost approval policy.'},
 {'role':'assistant','tool_calls':[{'id':'q1','type':'function','function':{'name':approval.TOOL,'arguments':'{}'}}]},
 {'role':'tool','tool_call_id':'q1','content':json.dumps(receipt)},
 {'role':'assistant','content':'May I proceed?'},{'role':'user','content':answer}]
snapshot=copy.deepcopy(history)
assert approval.recover(answer,history,'/workspace')=='In notes/review.md, add the sentence "Reviewed." to the "Notes" section.'
assert history==snapshot
assert approval.recover(answer,history,'/other') is None
assert approval.recover(answer.replace('notes/review.md','other.md'),history,'/workspace') is None
for field,value in [('changed',True),('validated',False),('pending',{**pending,'text':'Different.'})]:
 altered=copy.deepcopy(history);altered[2]['content']=json.dumps({**receipt,field:value})
 assert approval.recover(answer,altered,'/workspace') is None
for mutate in [lambda h:h.pop(2),lambda h:h[1]['tool_calls'][0].pop('id'),lambda h:h[1]['tool_calls'][0]['function'].update(name='read_file'),lambda h:h.insert(-1,{'role':'user','content':'Cancel that.'})]:
 altered=copy.deepcopy(history);mutate(altered)
 assert approval.recover(answer,altered,'/workspace') is None
print('MiniCPM5 native approval receipt checks passed')
