"""Require real fallback structural reads, input-hash guards and final checks."""
import argparse
import json
import os
from pathlib import Path
from sensenova_workflow_audit_v2 import audit as base_audit, MUTATORS


def results_for(row,requests,host):
    if host=='pi':
        return [(r['name'],r.get('details',{})) for r in row['tool_results'] if not r.get('is_error')]
    current=[r for r in requests if (r['case'],r['turn'])==(row['case_id'],row['turn'])]
    prior={m.get('tool_call_id') for m in current[0]['payload']['messages'] if m['role']=='tool'} if current else set()
    names={c['id']:c.get('function',{}).get('name') for r in current for m in r['payload']['messages'] if m['role']=='assistant' for c in m.get('tool_calls',[])}
    seen={}
    for request in current:
        for message in request['payload']['messages']:
            identifier=message.get('tool_call_id')
            if message['role']!='tool' or identifier in prior or not isinstance(message.get('content'),str):continue
            try:value,_=json.JSONDecoder().raw_decode(message['content'])
            except ValueError:continue
            if isinstance(value,dict) and not value.get('error'):seen[identifier]=(names.get(identifier),value)
    return list(seen.values())


def audit(pool,host):
    result=base_audit(pool,host);rows=[json.loads(s) for s in (pool/'raw.jsonl').read_text().splitlines()]
    requests=[json.loads(s) for s in (pool/'requests.jsonl').read_text().splitlines()]
    receipts=[];prepared=[]
    for row in rows:
        expected=dict(row['initial_tree']);project=os.path.realpath(str(Path(row['work'])/'project'))
        normalize=lambda path:os.path.realpath(path if os.path.isabs(path) else os.path.join(project,path))
        for name,value in results_for(row,requests,host):
            if name not in MUTATORS and not (value.get('route') and value.get('changed') is True):continue
            path=value.get('path')
            if not isinstance(path,str) or not isinstance(value.get('hash'),str):continue
            absolute=normalize(path)
            relative=os.path.relpath(absolute,project)
            if relative not in row['documents']:
                result['errors'].append([row['case_id'],row['turn'],'inspection target outside recorded project',path]);continue
            if name in MUTATORS:
                inspection=value.get('inspection') or {};reports=inspection.get('reports') or []
                needed={'table_edit':['tables','rows'],'list_edit':['lists'],'section_edit':['outline'],'frontmatter_edit':['keys']}[name]
                valid=(inspection.get('source')=='incise' and inspection.get('schema_version')==1
                    and inspection.get('guarded') is True and inspection.get('readers')==needed
                    and isinstance(inspection.get('path'),str) and normalize(inspection['path'])==absolute
                    and inspection.get('hash')==expected[relative] and len(reports)==len(needed)
                    and all(r.get('hash')==inspection.get('hash') and r.get('ok') is True
                            and isinstance(r.get('path'),str) and normalize(r['path'])==absolute for r in reports))
                if not valid:result['errors'].append([row['case_id'],row['turn'],'missing/mismatched guarded structural inspection',name])
                receipts.append({'case':row['case_id'],'turn':row['turn'],'file':relative,'readers':inspection.get('readers'),'input_hash':inspection.get('hash'),'output_hash':value['hash'],'valid':valid})
            else:
                if value.get('validated') is not True:result['errors'].append([row['case_id'],row['turn'],'unvalidated prepared route'])
                prepared.append({'case':row['case_id'],'turn':row['turn'],'route':value['route'],'scope':'Existing host-resolved preparation/source guards; no fabricated model reader call.'})
            expected[relative]=value['hash']
    result.update(inspection_receipts=receipts,prepared_routes=prepared)
    result['decision']='PASS native mechanics and inspection' if not result['errors'] else 'FAIL native mechanics/inspection'
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('host',choices=['pi','hermes']);parser.add_argument('pool',type=Path)
    args=parser.parse_args();print(json.dumps(audit(args.pool,args.host),indent=2))
