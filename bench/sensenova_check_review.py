"""Accept preserved explicit informational findings; never reformat benchmark fixtures."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import ornith_full as host
ROOT=Path(__file__).resolve().parents[1]
def normalized(findings):
    return Counter(json.dumps({k:v for k,v in f.items() if k!='span'},sort_keys=True) for f in findings)
def review_checks(plan,rows,checks):
    clean=0;preserved=[];unexpected=[];baseline={}
    by_hash={r['raw']['final_sha256']:r for r in rows}
    tasks=host.load_tasks()
    for entry in checks:
        report=entry['report']
        if report.get('changed') or report.get('written') or report.get('repaired'):
            unexpected.append({'reason':'Checker must remain read-only','report':report});continue
        if report['status']=='clean' and not report['findings']:clean+=1;continue
        row=by_hash.get(report['hash']);task=tasks[row['raw']['task_id']] if row else None
        if not task:
            unexpected.append({'reason':'Cannot identify checked document','report':report});continue
        fixture=task['fixture']
        if fixture not in baseline:
            baseline[fixture]=json.loads(subprocess.check_output([plan['binary'],'check',str(ROOT/fixture),'--json']))
        known=baseline[fixture]
        acceptable=(report['status']=='info' and bool(report['findings']) and
                    all(f['severity']=='info' and f['repair_class']=='explicit' for f in report['findings']) and
                    normalized(report['findings'])==normalized(known['findings']))
        if acceptable:preserved.append({'task_id':task['id'],'fixture':fixture,'finding_codes':[f['code'] for f in report['findings']],'class':'pre-existing explicit information; no reformatting requested'})
        else:unexpected.append({'reason':'New or non-informational finding','task_id':task['id'],'report':report})
    return {'accepted':not unexpected,'total':len(checks),'clean':clean,'preserved_informational_reports':preserved,'unexpected_reports':unexpected,
            'baseline_reports':baseline,'policy':'Only unchanged explicit informational findings are accepted against checked frozen inputs; no repairs are performed.'}
