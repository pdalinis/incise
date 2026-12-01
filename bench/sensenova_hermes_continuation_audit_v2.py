"""Audit stopped or complete continuation trials without assuming a successful exit."""
import argparse
from collections import Counter
import hashlib
import json
import shlex
from pathlib import Path
import subprocess
import urllib.request

from sensenova_hermes_everyday_v4 import ROOT, expected, sha
from sensenova_hermes_everyday_grade_v1 import document_matches
from sensenova_hermes_direct_menu_v1 import missing_direct_tools
from sensenova_hermes_qualify_audit_v1 import decode_response


def terminal_report_prefix(command, content, binary):
    """Accept a real pinned CLI check, retaining Hermes's appended repetition note."""
    try:
        tokens=shlex.split(command)
        if len(tokens)<4 or tokens[0] not in {'$INCISE_BIN', str(binary)} or tokens[1]!='check' or '--json' not in tokens:
            return None, ''
        details,end=json.JSONDecoder().raw_decode(content)
    except (ValueError,TypeError):
        return None, ''
    if not isinstance(details,dict) or details.get('exit_code')!=0:
        return None, ''
    return details, content[end:]


def audit(pool):
    plan=json.loads((pool/'plan.json').read_text())
    for name,digest in {**plan['source_sha256'],**plan['host_sha256'],**plan['fixture_sha256']}.items():
        assert sha(ROOT/name)==digest,name
    assert sha(plan['binary'])==plan['binary_sha256']
    assert json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/props'))==plan['runtime']
    rows=[json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
    order=[(c['id'],i) for c in plan['cases'] for i in range(1,len(c['turns'])+1)]
    assert [(r['case_id'],r['turn']) for r in rows]==order[:len(rows)]
    records,all_requests=[],[]
    for r in rows:
        case=next(c for c in plan['cases'] if c['id']==r['case_id']);step=case['turns'][r['turn']-1]
        if r['turn']==1:
            previous={n:(ROOT/plan['fixture_root']/n).read_text() for n in plan['documents']}
        assert r['initial_documents']==previous
        golden=expected(previous,step['operations'])
        correct=not r['unexpected_changes'] and all(document_matches(previous[n],golden[n],r['documents'][n],[op for op in step['operations'] if op['file']==n]) for n in golden)
        assert (r['mechanical_outcome']=='correct')==correct
        previous=r['documents']
        counts=Counter();deviations=[];nonstream=0
        for q in r['provider_requests']:
            all_requests.append(q)
            assert not missing_direct_tools(q['payload'],step['expected_direct_tools'])
            expected_wire={'model':plan['model'],'seed':plan['seed'],'max_tokens':4096,'parallel_tool_calls':False,**plan['sampling']}
            bad=[k for k,v in expected_wire.items() if q['payload'].get(k)!=v]
            if 'reasoning_effort' in q['payload']:bad.append('reasoning_effort')
            if q.get('response',{}).get('status')!=200:bad.append('response.status')
            if bad:deviations.append({'index':q['index'],'fields':bad})
            response=q.get('response')
            if not response:continue
            if any(line.startswith('data: ') for line in response['body'].splitlines()):
                _,calls,_=decode_response(response)
            else:
                nonstream+=1
                body=json.loads(response['body']);message=body['choices'][0]['message']
                calls=[c['function'] for c in message.get('tool_calls') or []]
            counts.update(c['name'] for c in calls)
        assert r['wire_ok']==(not deviations)
        traced=sum(t.get('event')=='request' for t in r['trace'])
        assert traced==len(r['provider_requests'])
        assert r['session_continuity'] and r['prior_prompt_preserved'] and r['project_guidance_seen'] and r['session_store_ok']
        for field,digest in [('host_overlay_sha256',Path(r['work'])/'bin/host-overlay/chat_completion_helpers.py'),('plugin_overlay_sha256',Path(r['work'])/'home/plugins/incise/safe_routed.py')]:
            assert sha(digest)==plan['expected_overlays'][field]
        # Inspect the final complete current-turn wire history. Native stream
        # display truncates long outputs; repeated results may carry prose notes.
        messages=r['provider_requests'][-1]['payload']['messages']
        positions=[i for i,m in enumerate(messages) if m.get('role')=='user' and r['prompt'] in str(m.get('content',''))]
        assert positions, 'Current user prompt absent; refuse to infer turn boundary'
        names={};arguments={};reports=[];successful=Counter();repeat_notes=[]
        for message in messages[positions[-1]+1:]:
            for call in message.get('tool_calls') or []:
                names[call['id']]=call['function']['name']
                arguments[call['id']]=json.loads(call['function']['arguments'])
            if message.get('role')!='tool':continue
            call_id=message.get('tool_call_id');name=names.get(call_id)
            try:details,_=json.JSONDecoder().raw_decode(message.get('content',''))
            except (ValueError,TypeError):continue
            if not isinstance(details,dict):continue
            if name in {'frontmatter_edit','table_edit','list_edit','section_edit'} and details.get('changed') is True:
                successful[name]+=1
            if name!='terminal':continue
            details,note=terminal_report_prefix(arguments[call_id].get('command',''),message.get('content',''),Path(r['work'])/'bin/incise')
            if details is None:continue
            if note.strip():repeat_notes.append(note.strip())
            for line in str(details.get('output','')).splitlines():
                try:value=json.loads(line)
                except ValueError:continue
                if not isinstance(value,dict) or value.get('schema_version')!=1 or not isinstance(value.get('findings'),list):continue
                path=Path(value.get('path',''))
                if path.is_absolute():path=path.relative_to(Path(r['work'])/'project')
                file=str(path)
                matches=file in r['documents'] and value.get('hash')==hashlib.sha256(r['documents'][file].encode()).hexdigest()
                reports.append({'file':file,'status':value.get('status'),'findings':len(value['findings']),'matches_final_bytes':matches,'written':value.get('written')})
        for name,report in r['checks'].items():
            base=json.loads(subprocess.check_output([plan['binary'],'check',str(ROOT/plan['fixture_root']/name),'--json']))
            normalize=lambda x:[{k:v for k,v in f.items() if k!='span'} for f in x['findings']]
            assert normalize(report)==normalize(base) and not report['written']
            assert report['hash']==hashlib.sha256(r['documents'][name].encode()).hexdigest()
        mutators={'frontmatter-set':'frontmatter_edit','table-update-cell':'table_edit','list-add-item':'list_edit','section-append':'section_edit'}
        edited={o['file'] for o in step['operations']}
        records.append({'case_id':r['case_id'],'turn':r['turn'],'document_correct':correct,'cli_exit_code':r['exit_code'],'wire_ok':r['wire_ok'],'deviations':deviations,'provider_requests':len(r['provider_requests']),'plugin_traced_requests':traced,'nonstream_summary_responses':nonstream,'actual_wire_call_names':dict(counts),'requested_incise_mutators_and_no_generic_file_tool':all(counts[mutators[o['op']]]>0 for o in step['operations']) and not counts['patch'] and not counts['write_file'], 'successful_incise_mutator_events':dict(successful),'actual_cli_check_reports':reports,'native_repeat_notes':repeat_notes,'all_mutated_files_have_final_check':edited.issubset({v['file'] for v in reports if v['matches_final_bytes'] and v['written'] is False}),'elapsed_s':r['elapsed_s']})
    complete_responses=[json.loads(line) for line in (pool/'responses.jsonl').read_text().splitlines()]
    assert complete_responses==[q for q in all_requests if 'response' in q]
    return {'raw_sha256':sha(pool/'raw.jsonl'),'auditor_sha256':sha(__file__),'records':records,'recorded_turns':len(rows),'unattempted_turns':len(order)-len(rows),'provider_requests':len(all_requests),'scope':'Mechanical/source/menu/wire/actual-CLI-check audit only. Factual and policy adjudication remain separate; nonzero native exit codes remain failures. No new inference.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('pool',type=Path);args=parser.parse_args()
    out=args.pool/'continuation_audit_v2.json';assert not out.exists()
    result=audit(args.pool);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
