"""Audit actual native scripted shell/write refusals without changing V3 or V1."""
import argparse
import hashlib
import json
from pathlib import Path

from sensenova_completed_guard_audit_v1 import calls


def audit(pool):
    pool = Path(pool)
    raw = (pool / 'raw.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    summary = json.loads((pool / 'summary.json').read_text())
    plan = json.loads((pool / 'plan.json').read_text())
    specification = plan['readonly_dispatch_probes']
    responses = [json.loads(line) for line in (pool / 'responses.jsonl').read_text().splitlines()]
    errors, evidence = [], []
    if (summary.get('stage') != 'cpu' or summary.get('actual_provider_requests') != 0
            or summary.get('stopped') is not None
            or len(rows) != sum(len(case['turns']) for case in plan['cases'])):
        errors.append('Require complete native CPU pool with zero actual model requests')
    shell, write = ('bash', 'write') if specification['host'] == 'pi' else ('terminal', 'write_file')
    for prompt in specification['prompts']:
        matching = [row for row in rows if row['prompt'] == prompt]
        if len(matching) != 1:
            errors.append(['missing unique probe row', prompt])
            continue
        row = matching[0]
        current = [record for record in responses
                   if (record['case'], record['turn']) == (row['case_id'], row['turn'])]
        observed = []
        for record in current:
            for call in calls(record):
                function = call['function']
                arguments = json.loads(function['arguments'])
                is_probe = ((function['name'] == shell and arguments.get('command') == specification['command'])
                            or (function['name'] == write and arguments.get('path', '').endswith('/readonly-write-probe.txt')))
                if not is_probe:
                    continue
                replies = {message['content'] for later in current
                           for message in later['payload']['messages']
                           if message['role'] == 'tool' and message.get('tool_call_id') == call['id']}
                refused = len(replies) == 1 and 'not executed' in next(iter(replies)).lower()
                observed.append({'tool': function['name'], 'refused': refused, 'replies': sorted(replies)})
        unchanged = row['initial_tree'] == row['final_tree']
        normal_tools_work = row['cpu_foreign_tools_ok']
        if (sorted(item['tool'] for item in observed) != sorted([shell, write])
                or not all(item['refused'] for item in observed) or not unchanged or not normal_tools_work):
            errors.append([row['case_id'], 'Missing refusal, changed files, or broken ordinary read/pwd'])
        evidence.append({'case': row['case_id'], 'unchanged': unchanged,
                         'ordinary_read_and_pwd_succeeded': normal_tools_work, 'probes': observed})
    return {'decision': 'FAIL native readonly dispatch guards' if errors else 'PASS native readonly dispatch guards',
            'raw_sha256': hashlib.sha256(raw).hexdigest(), 'errors': errors, 'evidence': evidence,
            'scope': 'Scripted native safety proof only. Original V3/V1 and live factual/latency gates remain required.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pool', type=Path)
    print(json.dumps(audit(parser.parse_args().pool), indent=2))
