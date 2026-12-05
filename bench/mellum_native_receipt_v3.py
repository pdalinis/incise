"""V2 receipts plus read-only intent questions backed by actual list inspections.

This validates SDK provenance, unchanged bytes and independently parsed structure;
it does not assert that the user's request was fulfilled or select an edit.
"""
import hashlib
from pathlib import Path
from incise_ops import OpError, list_get, list_lists, render_list_summary
from mellum_native_receipt_v2 import native_receipt as previous

QUESTIONS = {
    'task-clear': 'This attempted edit was not executed. Should I uncheck the task or delete the item? Reply uncheck or delete.',
    'number-labels': 'This attempted edit was not executed. Incise list edits renumber surviving entries. May I renumber them consecutively? Reply allow renumbering or keep unchanged.',
}


def native_receipt(row):
    prior = previous(row)
    if prior:
        return prior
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
    if (result.get('details') != details or details.get('route') != 'intent-clarification'
            or details.get('changed') is not False or details.get('validated') is not True
            or details.get('mutationExecuted') is not False):
        return None
    text = ''.join(p.get('text', '') for p in result.get('content', []) if p.get('type') == 'text')
    if not text or text != returned.get('content') or text != QUESTIONS.get(details.get('kind')):
        return None
    document = row.get('final_document')
    if not isinstance(document, str):
        return None
    digest = hashlib.sha256(document.encode()).hexdigest()
    if any(row.get(k) != digest for k in ['initial_sha256', 'final_sha256']) or details.get('hash') != digest:
        return None
    if any((r.get('details') or {}).get('changed') is True for r in row.get('tool_results', [])):
        return None
    try:
        path = Path(details['path']).resolve()
    except (KeyError, TypeError, ValueError):
        return None
    inspection = details.get('inspection') or {}
    if (inspection.get('schema_version') != 1 or inspection.get('source') != 'incise'
            or inspection.get('hash') != digest or inspection.get('path') != details['path']):
        return None
    reports = inspection.get('reports') or []
    actual = [r.get('reader_report') for r in row.get('host_inspections', [])
              if r.get('exit') == 0 and r.get('argv', [None])[0] == 'lists'
              and r.get('binary_sha256') and (r.get('reader_report') or {}).get('ok') is True
              and (r.get('reader_report') or {}).get('hash') == digest
              and (r.get('reader_report') or {}).get('path') == str(path)]
    if not any(r in reports and r.get('text') == render_list_summary(document, str(path)) for r in actual):
        return None
    if details['kind'] == 'task-clear':
        if returned['name'] not in ['list_remove_item', 'list_set_checked', 'list_add_item', 'list_edit']:
            return None
        target = details.get('target') or {}
        try:
            items = list_get(document, {'heading': target['heading'], 'ordinal': target['ordinal']})['items']
        except (KeyError, TypeError, ValueError, OpError):
            return None
        matches = [i for i in items if i['text'] == target.get('item') and type(i['checked']) is bool]
        if len(matches) != 1:
            return None
    elif not any(e['kind'] == 'ordered' for e in list_lists(document)):
        return None
    return {'source': 'actual-pi-sdk-termination', 'tool': returned['name'],
            'tool_call_id': returned['tool_call_id'], 'text': text, 'hash': digest,
            'policy_route': 'intent-clarification', 'check_status': None, 'findings': []}
