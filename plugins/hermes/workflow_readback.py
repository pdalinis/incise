"""Expose only a genuine list snapshot bound to a completed edit's output hash."""
import json
import os
import re


def list_snapshot(path, target, expected_hash, invoke, check_read):
    result = {'schema_version': 1, 'source': 'incise-items', 'phase': 'after_edit',
              'path': path, 'expected_hash': expected_hash, 'bound_to_edit': False}
    try:
        if (not isinstance(expected_hash, str) or not re.fullmatch('[0-9a-f]{64}', expected_hash)
                or not isinstance(target, dict) or not isinstance(target.get('heading'), str)
                or type(target.get('ordinal')) is not int or target['ordinal'] < 0):
            raise ValueError('Invalid readback address/hash')
        denied = check_read(path)
        if denied:
            return {**result, 'error': denied}
        code, report, _ = invoke(['items', path, '--args', json.dumps({'list': target})])
        value = report.get('list') if isinstance(report, dict) else None
        bound = (code == 0 and isinstance(report, dict) and report.get('ok') is True
                 and report.get('hash') == expected_hash and isinstance(report.get('path'), str)
                 and os.path.normcase(os.path.realpath(report['path'])) == os.path.normcase(os.path.realpath(path))
                 and isinstance(value, dict) and value.get('heading') == target.get('heading')
                 and value.get('ordinal') == target.get('ordinal') and isinstance(value.get('items'), list))
        if bound:
            return {**result, 'bound_to_edit': True, 'hash': expected_hash, 'report': report,
                    'message': 'Actual list contents after the edit, at its output hash. Use this snapshot for resulting item texts and checkbox states. The inspection receipt describes the earlier input, before this edit.'}
    except Exception:
        pass
    # A stale or failed read must not expose unbound contents as current state.
    return {**result, 'error': 'The edit completed, but its list readback could not be bound to the output hash. Do not repeat the completed mutation or claim these contents were verified.'}
