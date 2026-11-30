"""Validate audited streams; replay complete generations and account for terminal cancellations."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess

import wiki_campaign as shared


def classify(record):
    if record.get('schema_version') != 1 or record.get('terminal') not in ('eof', 'body_error', 'fetch_error'):
        raise RuntimeError('Unknown response-audit terminal record')
    data = base64.b64decode(record['body_base64'], validate=True)
    if record['body_bytes'] != len(data) or record['body_sha256'] != hashlib.sha256(data).hexdigest():
        raise RuntimeError('Response-audit byte commitment mismatch')
    if record['terminal'] == 'fetch_error':
        if record['status'] is not None or data or not record.get('error'):
            raise RuntimeError('Malformed pre-header failure record')
        return False, data
    if type(record.get('status')) is not int or (record['terminal'] == 'body_error' and not record.get('error')):
        raise RuntimeError('Malformed response status or body error')
    try:
        text = data.decode('utf8')
        frames = [line[5:].strip() for line in text.splitlines() if line.startswith('data:')]
        done = bool(frames) and frames[-1] == '[DONE]'
        events = [json.loads(frame) for frame in frames if frame != '[DONE]']
        finished = any(choice.get('finish_reason') is not None for event in events for choice in event.get('choices', []))
    except (UnicodeError, ValueError):
        done = finished = False
    return record['terminal'] == 'eof' and record['status'] == 200 and done and finished, data


def replay_stage(args, directory, rows):
    props = shared.load(args.work / 'server-props.json')
    config = {k: props[k] for k in ('chat_template', 'bos_token', 'eos_token')}
    cases, cancellations, budget_errors = [], [], []
    audits = 0
    for row in rows:
        trace = Path(row['trace_dir'])
        result = shared.load(trace / 'result.json')
        requests = sorted(trace.glob('request-*.json'))
        expected = [f'{i:04d}' for i in range(1, result['recorded_requests'] + 1)]
        if [p.stem.removeprefix('request-') for p in requests] != expected or [p.stem.removeprefix('audit-') for p in sorted(trace.glob('audit-*.json'))] != expected:
            raise RuntimeError('Every attempted request requires one immutable byte audit')
        for tag in expected:
            audit = shared.load(trace / f'audit-{tag}.json')
            if audit['tag'] != tag:
                raise RuntimeError('Response-audit tag changed')
            complete, data = classify(audit)
            audits += 1
            raw_path = trace / f'raw-{tag}.json'
            checkpoint = trace / f'turn-{tag}/checkpoint.json'
            if audit['status'] not in (None, 200):
                if not row.get('context_exhausted') or audit['terminal'] != 'eof' or not raw_path.is_file():
                    raise RuntimeError('Non-budget model API error')
                budget_errors.append({'task_id': row['task_id'], 'condition': row['condition'], 'tag': tag, 'status': audit['status']})
                continue
            if complete:
                if not raw_path.is_file() or not checkpoint.is_file():
                    raise RuntimeError('A complete generation lacks raw parser/checkpoint evidence')
                raw = shared.load(raw_path)
                if raw['status'] != 200 or raw['wire'].encode('utf8') != data or len(raw['slots']) != 1:
                    raise RuntimeError('Complete decoded and byte captures disagree')
                message = shared.load(checkpoint)['message']
                calls = [{'name': p['name'], 'arguments': p.get('arguments', {})} for p in message.get('content', []) if p.get('type') == 'toolCall']
                cases.append({'id': f"{row['task_id']}/{row['condition']}/{tag}", 'payload': shared.load(trace / f'request-{tag}.json'),
                              'raw': raw['slots'][0]['generated'], 'delivered_calls': calls})
                continue
            if tag != expected[-1] or not (row['timed_out'] or row['turn_capped']):
                raise RuntimeError('Only a final budget-ending request may lack a complete generation')
            previous = trace / f'turn-{int(tag)-1:04d}/checkpoint.json'
            before = shared.load(previous)['files'] if previous.is_file() else shared.load(trace / 'initial-files.json')
            if result['final_files'] != before:
                raise RuntimeError('A cancelled incomplete generation changed source bytes')
            if checkpoint.is_file():
                cp = shared.load(checkpoint)
                if cp['files'] != before or cp.get('tool_results') or any(p.get('type') == 'toolCall' for p in cp['message'].get('content', [])):
                    raise RuntimeError('A cancelled incomplete generation delivered an executable call')
            cancellations.append({'task_id': row['task_id'], 'condition': row['condition'], 'tag': tag,
                                  'terminal': audit['terminal'], 'observed_bytes': len(data), 'body_sha256': audit['body_sha256']})
    config['cases'] = cases
    shared.new_json(directory / 'parser-input.json', config)
    parsed = json.loads(subprocess.check_output([str(args.probe), str(directory / 'parser-input.json')], text=True))
    if len(parsed) != len(cases) or any('error' in r or not r.get('same_calls_as_delivered') for r in parsed):
        raise RuntimeError('Native parser replay disagrees with delivered complete calls')
    shared.new_json(directory / 'parser-replay.json', {'records': parsed, 'partial_sessions': cancellations,
        'non_generation_budget_errors': budget_errors, 'byte_audited_requests': audits,
        'capture_policy': 'terminal-v1', 'all_requests_accounted': True,
        'limitation': 'Cancellation records contain the exact bytes observed by the response reader, not a completed generation or a packet capture. They never establish parser correctness for unfinished output.'})
