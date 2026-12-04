"""Audit native workflow states, current-turn check receipts and family menus.

This does not grade generated factual replies or replace their sealed review.
Hermes UI truncation is avoided by reading complete actual provider messages.
"""
import argparse
import hashlib
import json
from pathlib import Path
from sensenova_hermes_family_v1 import request_family


MUTATORS={'table_edit','list_edit','section_edit','frontmatter_edit'}


def audit(pool, host):
    rows=[json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
    requests=[json.loads(line) for line in (pool/'requests.jsonl').read_text().splitlines()]
    errors=[];checks=[];menus=0
    plan=json.loads((pool/'plan.json').read_text())
    for row in rows:
        key=(row['case_id'],row['turn'])
        if row['wrong_documents'] or row['unexpected_changes'] or row['exit_code']!=0:
            errors.append([*key,'document/runtime failure'])
        if not all(row.get(field) for field in ['wire_ok','session_continuity']):
            errors.append([*key,'wire/resume failure'])
        current=[r for r in requests if (r['case'],r['turn'])==key]
        family=request_family(row['prompt'])
        for request in current:
            names={t['function']['name'] for t in request['payload'].get('tools',[])}
            if family and not names.intersection(MUTATORS)<={family+'_edit'}:
                errors.append([*key,'unrelated owned-family mutator declared'])
            if not {'read','bash'}.issubset(names) and host=='pi':
                errors.append([*key,'ordinary foreign read/bash unavailable'])
            if not {'read_file','terminal'}.issubset(names) and host=='hermes':
                errors.append([*key,'ordinary foreign file/terminal unavailable'])
            menus+=1
        values={}
        if host=='pi':
            values={str(i):t.get('details',{}) for i,t in enumerate(row['tool_results'])}
        else:
            # Normalized Hermes CLI events use synthetic hermes-N ids. Wire
            # ids are authoritative; exclude ids already present at turn entry.
            prior={m.get('tool_call_id') for m in current[0]['payload']['messages'] if m['role']=='tool'} if current else set()
            ids={c['id'] for request in current for message in request['payload']['messages'] if message['role']=='assistant'
                 for c in (message.get('tool_calls') or []) if c.get('function',{}).get('name') in (MUTATORS | set(plan.get('prepared_tool_names',[])))} - prior
            for request in current:
                for message in request['payload']['messages']:
                    if message['role']!='tool' or message.get('tool_call_id') not in ids or not isinstance(message.get('content'),str):continue
                    try:value,_=json.JSONDecoder().raw_decode(message['content'])
                    except ValueError:continue
                    if isinstance(value,dict):values[message['tool_call_id']]=value
        last={}
        for value in values.values():
            if value.get('changed') is not True:continue
            verification=value.get('verification',{})
            report=verification.get('report',{})
            if not verification.get('verified') or value.get('hash')!=report.get('hash'):
                errors.append([*key,'unverified mutation'])
            path=value.get('path','')
            matches=[name for name in row['documents'] if path==name or path.endswith('/'+name)]
            if len(matches)!=1:errors.append([*key,'unresolved verification target']);continue
            last[matches[0]]=report.get('hash')
            checks.append({'case':key[0],'turn':key[1],'file':matches[0],'hash':report.get('hash'),'status':report.get('status'),'findings':len(report.get('findings',[]))})
        changed={name for name,text in row['documents'].items() if text!=row['initial_documents'][name]}
        for name in changed:
            actual=row['final_tree'][name]
            if last.get(name)!=actual:errors.append([*key,'final changed file lacks matching current-turn check',name])
    expected=sum(len(case['turns']) for case in plan['cases'])
    if len(rows)!=expected:errors.append(['incomplete',len(rows),expected])
    return {'host':host,'turns':len(rows),'expected_turns':expected,'requests':menus,'checks':checks,'errors':errors,
            'raw_sha256':hashlib.sha256((pool/'raw.jsonl').read_bytes()).hexdigest(),
            'decision':'PASS native mechanics only' if not errors else 'FAIL native mechanics',
            'scope':'Generated factual accuracy, method recovery and inclusive latency require separate review. CPU evidence is not model accuracy.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('host',choices=['pi','hermes']);parser.add_argument('pool',type=Path)
    args=parser.parse_args();print(json.dumps(audit(args.pool,args.host),indent=2))
