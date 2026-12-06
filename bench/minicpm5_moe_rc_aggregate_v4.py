#!/usr/bin/env python3
"""Audit immutable host pools. Completion, bytes and narration are separate endpoints."""
import argparse, collections, hashlib, json
from pathlib import Path


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def usages(record):
    body = record['response_body']
    if 'event-stream' not in record['content_type']:
        value = json.loads(body)
        return [value['usage']] if value.get('usage') else []
    result = []
    for line in body.splitlines():
        if line.startswith('data: ') and line[6:] != '[DONE]':
            value = json.loads(line[6:])
            if value.get('usage'):
                result.append(value['usage'])
    return result


def audit(pools, host_filters=None):
    findings, summaries, seen, hashes, preserved_read_findings = [], {}, set(), {}, []
    for pool in pools:
        plan = json.loads((pool/'plan.json').read_text())
        rows, wire = lines(pool/'raw.jsonl'), lines(pool/'wire.jsonl')
        selected_host = (host_filters or {}).get(str(pool))
        if selected_host:
            rows = [row for row in rows if row['host'] == selected_host]
            wire = [row for row in wire if row['host'] == selected_host]
        measured_hosts = {row['host'] for row in rows}
        for filename, digest in plan['source_sha256'].items():
            if not any(filename.startswith('plugins/'+host+'/') for host in measured_hosts):
                continue
            if filename in hashes and hashes[filename] != digest:
                findings.append({'pool': str(pool), 'finding': 'mixed candidate source: '+filename})
            hashes[filename] = digest
        for row in rows:
            key = (row['host'], row['seed'], row['case'])
            errors = []
            if key in seen:
                errors.append('duplicate attempt')
            seen.add(key)
            if row['stage'] != 'live':
                errors.append('not live evidence')
            if row.get('source_pin_findings'):
                errors.append('source pin mismatch')
            if row['exit_code'] or row['normalized'].get('error') or row['normalized'].get('capped'):
                errors.append('host incomplete, capped or failed')
            if not row['exact_document'] or row['final_sha256'] != row['expected_sha256']:
                errors.append('incorrect final bytes')
            if row.get('incorrect_intermediate'):
                errors.append('incorrect intermediate bytes')
            if not row['wire_ok']:
                errors.append('wire configuration or transport failure')
            if not row['final_reply'].strip() and not row.get('native_executor_result'):
                errors.append('no actual final narration or native executor completion')
            if row['final_check']['hash'] != row['final_sha256']:
                errors.append('stale checker')
            if row['final_check']['status'] not in ('clean', 'info'):
                # A query must preserve intentionally malformed frozen fixtures.
                # This is not a new clean status or permission to repair the file.
                unchanged_query = (row.get('read_outcome') == 'correct' and row.get('changed') is False
                    and row['initial_sha256'] == row['final_sha256'] == row['expected_sha256']
                    and all(item.get('argv', [''])[0] in {'schema', '--version', 'tables', 'rows', 'check'} and not item.get('inspection') and not item.get('check') for item in row['cli']))
                if unchanged_query:
                    preserved_read_findings.append({'host':key[0], 'seed':key[1], 'case':key[2], 'pool':str(pool), 'report':row['final_check']})
                else:
                    errors.append('checker warning or error')
            if row.get('read_outcome') not in (None, 'correct'):
                errors.append('incorrect structured read')
            if row.get('answer_terms_present') is False:
                errors.append('missing required answer')
            if row.get('session_checkpoints_exact') is False:
                errors.append('incorrect session checkpoint')
            if row.get('shell_output_verified') is False or any(not x['exact'] for x in row.get('extra_files', {}).values()):
                errors.append('mixed code or command incomplete')
            for item in row['cli']:
                if item.get('inspection'):
                    receipt = item['inspection']
                    if len(receipt['readers']) != 4 or any(r.get('report', {}).get('hash') != receipt['hash'] for r in receipt['readers']):
                        errors.append('inspection does not match input')
                if item.get('check') and item['check']['hash'] not in row.get('expected_intermediate_sha256', [row['expected_sha256']]):
                    errors.append('incorrect intermediate bytes')
            requests = [x for x in wire if (x['host'], x['seed'], x['case']) == key]
            if len(requests) != row['wire_requests']:
                errors.append('request ledger disagreement')
            if not row.get('checkpoints') and len(requests) > row.get('max_turns', plan['max_turns']):
                errors.append('provider turn budget exceeded')
            for request in requests:
                payload = request['request']
                if (request['status'] != 200 or payload.get('model') != plan['model']
                        or payload.get('max_tokens') != plan['max_tokens']
                        or payload.get('chat_template_kwargs', {}).get('enable_thinking') is not False
                        or payload.get('parallel_tool_calls') is not False):
                    errors.append('unexpected provider configuration')
            if errors:
                findings.append({'host': key[0], 'seed': key[1], 'case': key[2], 'pool': str(pool), 'findings': sorted(set(errors))})
        for host in sorted({r['host'] for r in rows}):
            own = [r for r in rows if r['host'] == host]
            requests = [r for r in wire if r['host'] == host]
            output = sum(u.get('completion_tokens', 0) for r in requests for u in usages(r))
            summaries[str(pool)+':'+host] = {
                'attempted': len(own), 'planned': len(plan['cases'])*len(plan['seeds']),
                'exact_final_documents': sum(r['exact_document'] for r in own),
                'mean_inclusive_seconds': sum(r['elapsed_s'] for r in own)/len(own),
                'mean_output_tokens': output/len(own), 'provider_requests': len(requests),
                'native_executor_completions': sum(bool(r.get('native_executor_result')) for r in own),
                'checker_statuses': dict(collections.Counter(r['final_check']['status'] for r in own)),
            }
    complete = bool(summaries) and all(s['attempted'] == s['planned'] for s in summaries.values())
    return {'pools': [str(p) for p in pools], 'host_filters': host_filters or {}, 'pool_sha256': {str(p): {name: hashlib.sha256((p/name).read_bytes()).hexdigest() for name in ['plan.json','raw.jsonl','wire.jsonl']} for p in pools}, 'source_sha256': hashes, 'summaries': summaries,
            'findings': findings, 'preexisting_findings_preserved_by_queries': preserved_read_findings, 'all_selected_cohorts_collected': complete,
            'mechanical_pass': complete and not findings,
            'narration_review': 'Requires separate operator review against tool results and user intent.',
            'qualified_release_candidate': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pools', nargs='+', type=Path)
    parser.add_argument('--select-host', action='append', default=[], metavar='HOST:POOL', help='Select one host without changing a historical mixed-host pool.')
    args = parser.parse_args(); filters = {}
    for value in args.select_host:
        host, path = value.split(':', 1)
        if host not in ('pi','hermes') or Path(path) not in args.pools: parser.error('Invalid host or pool selection: '+value)
        filters[str(Path(path))] = host
    print(json.dumps(audit(args.pools, filters), indent=2))
