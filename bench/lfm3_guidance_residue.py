#!/usr/bin/env python3
"""Offline analysis of frozen packaged-guidance traces; no inference or regrading."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/'bench/results/lfm3_guidance_retention_v1_20261121'
PREFIX=ROOT/'bench/results/lfm3_guidance_residue_v1_20261121'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,list):
        for child in value:yield from strings(child)
    elif isinstance(value,dict):
        for child in value.values():yield from strings(child)

def analyze():
    rows=[json.loads(line) for line in Path(str(SOURCE)+'_sessions.jsonl').read_text().splitlines()]
    records=[];inputs={str(p.relative_to(ROOT)):sha(p) for p in (Path(str(SOURCE)+'_sessions.jsonl'),Path(str(SOURCE)+'_manifest.json'),Path(str(SOURCE)+'_analysis.json'))}
    for row in rows:
        if 'answer_check' not in row:continue
        if row['configuration_errors']:raise RuntimeError('recorded configuration failure')
        trace=ROOT/row['trace_dir'];turn_paths=sorted(trace.glob('turn-*.json'));request_paths=sorted(trace.glob('request-*.json'))
        for path in turn_paths+request_paths:inputs[str(path.relative_to(ROOT))]=sha(path)
        turns=[json.loads(p.read_text()) for p in turn_paths];requests=[json.loads(p.read_text()) for p in request_paths]
        messages=turns[-1]['messages']
        query_results=[m for m in messages if m['role']=='toolResult' and m['toolName']=='table_query' and not m.get('isError')]
        if len(query_results)!=1:raise RuntimeError('expected one exact query result')
        result=query_results[0];query=result['details']['query'];report=result['details']['report']
        query_turn=next(i for i,t in enumerate(turns) if any(m.get('toolCallId')==result['toolCallId'] for m in t['messages'] if m['role']=='toolResult'))
        description=next(t['function']['description'] for p in requests for t in p.get('tools',[]) if t['function']['name']=='table_query')
        described=json.JSONDecoder().raw_decode(description.split('Execute the host-resolved table query ',1)[1])[0]
        if described!=query:raise RuntimeError('executed query differs from description')
        followup=requests[query_turn+1];canonical=json.dumps(query,separators=(',',':'),ensure_ascii=False)
        post_reads=[];completed=False;before=''
        results_by_id={m['toolCallId']:m for m in messages if m['role']=='toolResult'}
        for message in messages:
            if message['role']=='toolResult' and message['toolCallId']==result['toolCallId']:completed=True
            if message['role']!='assistant':continue
            before=''.join(p.get('thinking','') for p in message.get('content',[]) if p['type']=='thinking')
            for call in message.get('content',[]):
                if completed and call['type']=='toolCall' and call['name']=='read':
                    outcome=results_by_id.get(call['id'],{})
                    post_reads.append({'arguments':call['arguments'],'is_error':outcome.get('isError',False),
                        'error_text':''.join(p.get('text','') for p in outcome.get('content',[]) if p['type']=='text') if outcome.get('isError') else None,
                        'reasoning_excerpt':before[-1800:]})
        elapsed=row['checkpoints']['8']['elapsed_s'];query_s=turns[query_turn]['elapsed_s']
        records.append({'task_id':row['task_id'],'seed':row['seed'],'condition':row['condition'],'trace_dir':row['trace_dir'],
            'elapsed_s':elapsed,'query_completed_s':query_s,'after_query_s':max(0,elapsed-query_s),
            'output_tokens':row['checkpoints']['8']['completion_tokens'],'answer_check_passed':row['answer_check']['passed'],
            'report':report,'query':query,'post_query_reads':post_reads,
            'followup_tools':[t['function']['name'] for t in followup.get('tools',[])],
            'canonical_query_in_followup_messages':any(canonical in text for text in strings(followup['messages'])),
            'thinking_characters':sum(len(p.get('thinking','')) for m in messages if m['role']=='assistant' for p in m.get('content',[]) if p['type']=='thinking')})
    if len(records)!=48:raise RuntimeError('incomplete read population')
    guided=[r for r in records if r['condition']=='guided-package'];control=[r for r in records if r['condition']=='plain-package']
    reread=[r for r in guided if r['post_query_reads']]
    totals={'guided_read_trials':len(guided),'guided_trials_with_rereads':len(reread),
        'guided_reread_attempts':sum(len(r['post_query_reads']) for r in guided),
        'guided_reread_errors':sum(p['is_error'] for r in guided for p in r['post_query_reads']),
        'reread_trial_ids':[(r['task_id'],r['seed']) for r in reread],
        'guided_total_read_seconds':sum(r['elapsed_s'] for r in guided),
        'guided_after_query_seconds':sum(r['after_query_s'] for r in guided),
        'reread_trials_seconds':sum(r['elapsed_s'] for r in reread),
        'followups_without_query_tool':sum('table_query' not in r['followup_tools'] for r in guided),
        'followups_without_canonical_query_text':sum(not r['canonical_query_in_followup_messages'] for r in guided),
        'additional_seconds_to_meet_frozen_20pct_gate':sum(r['elapsed_s'] for r in guided)-.8*sum(r['elapsed_s'] for r in control)}
    return {'classification':'offline analysis only; no model-visible or grading changes','source_prefix':str(SOURCE.relative_to(ROOT)),
        'source_hashes':inputs,'analysis_source_sha256':sha(Path(__file__)),'totals':totals,'records':records,
        'interpretation':'Tool-menu removal is observed. Missing persistent execution provenance is a causal hypothesis, not proof: the user request and earlier model reasoning remain available. Confinement failures are benchmark-specific; preserve them and do not tune their text or bypass confinement.'}

def main():
    analysis=analyze()
    with Path(str(PREFIX)+'_analysis.json').open('x') as f:json.dump(analysis,f,indent=2);f.write('\n')
    t=analysis['totals'];guided=[r for r in analysis['records'] if r['condition']=='guided-package']
    report=ROOT/'bench/LFM3_GUIDANCE_RESIDUE_V1_REPORT.md';title='Base LFM3 guidance residue v1 trace analysis'
    with report.open('x') as f:f.write('# '+title+'\n')
    subprocess.run(['incise','outline',str(report),'--json'],check=True)
    selected='\n'.join(f'- {r["task_id"]}, seed {r["seed"]}: {r["elapsed_s"]:.2f} seconds; {len(r["post_query_reads"])} extra reads; '+str(sum(p['is_error'] for p in r['post_query_reads']))+' errors.' for r in guided if r['post_query_reads'])
    sections=[('Observed cost','The completed retention pool remains unchanged and its overall gate remains failed. This analysis consumes the 48 supported read traces only and neither resamples nor regrades outcomes. Of 24 guided read trials, '+str(t['guided_trials_with_rereads'])+' attempt another read, totaling '+str(t['guided_reread_attempts'])+' attempts and '+str(t['guided_reread_errors'])+' confinement errors. Those trials consume '+f'{100*t["reread_trials_seconds"]/t["guided_total_read_seconds"]:.1f}'+'% of guided read time. Across all guided trials, '+f'{100*t["guided_after_query_seconds"]/t["guided_total_read_seconds"]:.1f}'+'% of elapsed time follows the first successful exact query. This includes later model generation and any later tool execution; it is not a measurement of raw-read I/O alone.\n\n'+selected+'\n\nReaching the frozen 20% latency threshold would require another '+f'{t["additional_seconds_to_meet_frozen_20pct_gate"]:.2f}'+' seconds saved across all 24 guided read trials. This descriptive gap does not justify excluding slow trials or changing the gate.'),
        ('Interface evidence and limits','After successful queries, all '+str(t['followups_without_query_tool'])+' guided follow-up requests expose only read. The table_query declaration containing the host-resolved table/filter disappears. Its exact canonical query is absent from '+str(t['followups_without_canonical_query_text'])+' follow-up message histories, and the result contains only table cells/counts plus the generic note. That note points to the query in the tool description even though the description is no longer in the menu. Trusted structured query metadata still exists in host-side details.query, which is not included in the model-visible text.\n\nThis is loss of an explicit execution receipt, not proof that the model has forgotten every filter. The original user request and prior model reasoning remain available; earlier reasoning sometimes guesses or restates a filter. The reread traces question whether the zero-argument call applied the right filter, whether two matches can answer singular wording, and whether quoted OR is literal. A persistent executed-query receipt is therefore a testable interface hypothesis.\n\nBoth failed reads in the compound seed-1901 trial point at the repository source instead of the copied fixture and receive the unchanged benchmark confinement refusal. The model then treats that error as possible file text. These failures can inflate benchmark latency and are not Incise query-executor defects. Do not weaken confinement, alter those refusal messages or relabel these trials.'),
        ('Next bounded experiment','Keep the current experimental implementation and exact generic note unchanged. Test a benchmark-only prefix containing the already executed details.query, without exposing raw documents, adding answer keys, removing read, changing tool schemas, changing the user request or modifying confinement. A small paired population should include the three residual task IDs plus clean controls before another broad retention run. Fresh seeds, fixed endpoints/stops and a committed preregistration are required before inference. The snapshot alone does not establish that a receipt will reduce latency or improve answers.'),
        ('Evidence','Prefix: '+str(PREFIX.relative_to(ROOT))+'. Analysis JSON includes all 48 read summaries, original trace paths, executed queries, exact reports, follow-up menus, timings, reasoning excerpts for extra reads and SHA-256 identities for every consumed pool/request/turn file. The final packaged-retention report and all historical pools remain current in their recorded scopes. No production code, sampling, task bytes or grading changed in this analysis.')]
    for heading,body in sections:subprocess.run(['incise','section-insert',str(report),'--args',json.dumps({'section':title,'position':'last-child','heading':heading,'body':body}),'--quiet'],check=True)
    subprocess.run(['incise','check',str(report),'--json'],check=True)
    print(json.dumps(totals:=analysis['totals']),flush=True)

if __name__=='__main__':main()
