"""Actual SDK termination receipts for checked writes and verified read-only policy replies."""
import hashlib
import json
from pathlib import Path

from incise_ops import section_outline
from mellum_native_receipt_v1 import native_receipt as write_receipt


def native_receipt(row):
    receipt = write_receipt(row)
    if receipt:
        return receipt
    if row.get('error') or row.get('capped'):
        return None
    events = row.get('tool_execution_events') or []
    if not events:
        return None
    event = events[-1]
    result = event.get('result') or {}
    if (event.get('is_error') or result.get('terminate') is not True
            or event.get('provider_request_count') != len(row.get('provider_requests', []))):
        return None
    returned = next((r for r in row.get('tool_results', []) if r.get('tool_call_id') == event.get('tool_call_id')), None)
    if not returned or returned.get('is_error') or returned.get('name') != event.get('name'):
        return None
    details = returned.get('details') or {}
    if result.get('details') != details or details.get('changed') is not False or details.get('validated') is not True:
        return None
    text = ''.join(p.get('text', '') for p in result.get('content', []) if p.get('type') == 'text')
    if not text or text != returned.get('content'):
        return None
    document = row.get('final_document')
    if not isinstance(document, str):
        return None
    final_hash = hashlib.sha256(document.encode()).hexdigest()
    if row.get('initial_sha256') != final_hash or row.get('final_sha256') != final_hash:
        return None
    if any((r.get('details') or {}).get('changed') is True for r in row.get('tool_results', [])):
        return None
    route = details.get('route')
    if route == 'approval-request':
        if (returned['name'] != 'approval_request_target'
                or text != 'No Incise edit was performed. May I proceed with your requested edit?'):
            return None
    elif route == 'section-clarification':
        heading, candidates = details.get('heading'), details.get('candidates')
        if (returned['name'] != 'section_clarification_target' or details.get('hash') != final_hash
                or not isinstance(heading, str) or not isinstance(candidates, list)):
            return None
        expected = [entry['path'] for entry in section_outline(document)
                    if entry['text'] == heading or entry['path'] == heading]
        if len(expected) < 2 or len(set(expected)) != len(expected) or candidates != expected:
            return None
        actual_text = ('Unchanged: more than one section matches ' + json.dumps(heading, ensure_ascii=False)
                       + ':\n' + '\n'.join('- ' + path for path in expected) + '\nWhich section should I rename?')
        if text != actual_text or not isinstance(details.get('path'), str):
            return None
        path = Path(details['path']).resolve()
        if not any(reader.get('exit') == 0 and reader.get('argv', [None])[0] == 'outline'
                   and reader.get('binary_sha256') and reader.get('reader_report', {}).get('ok') is True
                   and reader['reader_report'].get('hash') == final_hash
                   and isinstance(reader['reader_report'].get('path'), str)
                   and Path(reader['reader_report']['path']).resolve() == path
                   for reader in row.get('host_inspections', [])):
            return None
    elif route == 'condition-result':
        if returned['name'] != 'condition_result_target' or details.get('hash') != final_hash:
            return None
        prefix = 'Unchanged: heading '
        if not text.startswith(prefix):
            return None
        try:
            heading, end = json.JSONDecoder().raw_decode(text[len(prefix):])
            path = Path(details['path']).resolve()
        except (ValueError, TypeError, KeyError, OSError):
            return None
        if (not isinstance(heading, str)
                or text[len(prefix) + end:] != ' does not exist. The requested condition is false; no edit was performed.'
                or any(entry['text'] == heading or entry['path'] == heading for entry in section_outline(document))):
            return None
        observed = False
        for reader in row.get('host_inspections', []):
            report = reader.get('reader_report') or {}
            if (reader.get('exit') == 0 and reader.get('argv', [None])[0] == 'outline'
                    and reader.get('binary_sha256') and report.get('ok') is True
                    and report.get('hash') == final_hash and isinstance(report.get('path'), str)
                    and Path(report['path']).resolve() == path):
                observed = True
        if not observed:
            return None
    else:
        return None
    return {'source': 'actual-pi-sdk-termination', 'tool': returned['name'],
            'tool_call_id': returned['tool_call_id'], 'text': text, 'hash': final_hash,
            'policy_route': route, 'check_status': None, 'findings': []}
