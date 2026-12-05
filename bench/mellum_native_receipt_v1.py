"""Recognize only a real successful Pi SDK termination with matching file/check receipts."""


def native_receipt(row):
    if row.get('error') or row.get('capped'):
        return None
    events = row.get('tool_execution_events') or []
    if not events:
        return None
    event = events[-1]
    result = event.get('result') or {}
    if event.get('is_error') or result.get('terminate') is not True:
        return None
    if event.get('provider_request_count') != len(row.get('provider_requests', [])):
        return None
    returned = next((r for r in row.get('tool_results', []) if r.get('tool_call_id') == event.get('tool_call_id')), None)
    if not returned or returned.get('is_error') or returned.get('name') != event.get('name'):
        return None
    text = ''.join(p.get('text', '') for p in result.get('content', []) if p.get('type') == 'text')
    if not text or text != returned.get('content'):
        return None
    details = returned.get('details') or {}
    verification = details.get('verification') or {}
    report = verification.get('report') or {}
    if details.get('changed') is not True or details.get('validated') is not True:
        return None
    if verification.get('verified') is not True or report.get('hash') != details.get('hash'):
        return None
    if report.get('schema_version') != 1 or report.get('status') not in {'clean', 'info', 'warning', 'error'} or not isinstance(report.get('findings'), list):
        return None
    final_hash = row.get('final_sha256') or row.get('final_hash')
    if final_hash != details.get('hash'):
        return None
    return {'source': 'actual-pi-sdk-termination', 'tool': returned['name'],
            'tool_call_id': returned['tool_call_id'], 'text': text, 'hash': final_hash,
            'check_status': report.get('status'), 'findings': report.get('findings')}
