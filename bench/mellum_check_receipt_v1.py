"""Accept actual SDK checker metadata, never a model's claim about a check."""
from pathlib import Path


def check_receipt(row):
    final_hash = row.get('final_sha256') or row.get('final_hash')
    for event in reversed(row.get('tool_execution_events') or []):
        if event.get('is_error'):
            continue
        returned = next((r for r in row.get('tool_results', [])
                         if r.get('tool_call_id') == event.get('tool_call_id')), None)
        if not returned or returned.get('is_error') or returned.get('name') != event.get('name'):
            continue
        result = event.get('result') or {}
        details = returned.get('details') or {}
        if result.get('details') != details:
            continue
        text = ''.join(p.get('text', '') for p in result.get('content', []) if p.get('type') == 'text')
        if not text or text != returned.get('content'):
            continue
        verification = details.get('verification') or {}
        report = verification.get('report') or {}
        if (verification.get('source') != 'incise-check' or verification.get('verified') is not True
                or verification.get('exitCode') != 0 or report.get('schema_version') != 1
                or not final_hash or report.get('hash') != final_hash or details.get('hash') != final_hash
                or report.get('status') not in {'clean', 'info', 'warning', 'error'}
                or not isinstance(report.get('findings'), list)):
            continue
        try:
            path = str(Path(details['path']).resolve())
            if str(Path(report['path']).resolve()) != path:
                continue
        except (KeyError, TypeError, ValueError, OSError):
            continue
        return {'source': 'actual-pi-sdk-check-receipt', 'tool_call_id': returned['tool_call_id'],
                'path': path, 'hash': final_hash, 'status': report['status'], 'findings': report['findings']}
    return None
