"""Read-only report binding. No parsing/reimplementation of Markdown operations."""


def verify(path, expected_hash, invoke, check_read):
    denied = check_read(path)
    if denied:
        return {'source': 'incise-check', 'verified': False, 'error': denied}
    try:
        code, report, _ = invoke(['check', path])
        verified = (code == 0 and isinstance(report, dict) and report.get('schema_version') == 1
                    and report.get('hash') == expected_hash
                    and report.get('status') in {'clean', 'info', 'warning', 'error'}
                    and isinstance(report.get('findings'), list))
        return {'source': 'incise-check', 'verified': verified, 'exitCode': code, 'report': report,
                'message': ((f"Read-only structural check matches the edit hash: {report['status']}; "
                             f"{len(report['findings'])} finding(s). No repairs applied. "
                             + ("This report is not clean. Report its literal status; verified means the check matches "
                                "these bytes, not that it has no findings. "
                                if report['status'] != 'clean' or report['findings'] else "")
                             + "This checker report does not confirm requested values, item counts, checkbox states "
                             "or content preservation. Report those as edit outcomes separately from checker findings.") if verified else
                            'The edit succeeded but its resulting bytes could not be verified. Do not claim validation.')}
    except Exception as error:
        return {'source': 'incise-check', 'verified': False, 'error': str(error),
                'message': 'The edit succeeded but incise check could not run. Do not claim validation.'}
