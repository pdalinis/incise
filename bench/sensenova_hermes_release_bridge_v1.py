"""Verify metadata-only release parity against the frozen full scripted control."""
import argparse
import copy
import json
from pathlib import Path
import re

from sensenova_hermes_qualify_audit_v1 import ROOT, sha, verify_pins


def normalize(value, raw):
    workspace = str(Path(raw['sandbox']).parent)
    ids = []
    for request in raw['provider_requests']:
        for message in request['payload']['messages']:
            for call in message.get('tool_calls') or []:
                if call.get('id') and call['id'] not in ids:
                    ids.append(call['id'])
    def visit(item):
        if isinstance(item, dict):
            return {k: visit(v) for k, v in item.items()}
        if isinstance(item, list):
            return [visit(v) for v in item]
        if isinstance(item, str):
            item = item.replace(workspace, '<PRIVATE_WORKSPACE>')
            for index, call_id in enumerate(ids):
                item = item.replace(call_id, f'<SCRIPTED_TOOL_CALL_{index}>')
            return re.sub(r'(?m)^Conversation started:[^\n]+', 'Conversation started: <HOST_CALENDAR_DATE>', item)
        return item
    return visit(copy.deepcopy(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    verify_pins(plan)
    preparation = json.loads((ROOT / plan['release_preparation']).read_text())
    for file, digests in preparation['allowed_metadata_changes'].items():
        assert sha(ROOT / file) == digests['after_sha256']
    pool = ROOT / plan['results']['cpu']
    destination = pool / 'release_parity_v1.json'
    assert not destination.exists(), 'Never overwrite evidence'
    baseline = ROOT / plan['bridge_baseline']
    old = [json.loads(s) for s in (baseline / 'raw.jsonl').read_text().splitlines()]
    new = [json.loads(s) for s in (pool / 'raw.jsonl').read_text().splitlines()]
    assert len(old) == len(new) == 48
    changed = []
    for before, after in zip(old, new):
        a, b = before['raw'], after['raw']
        assert a['task_id'] == b['task_id']
        assert before['outcome'] == after['outcome'] == 'correct'
        assert a['initial_sha256'] == b['initial_sha256'] and a['final_document'] == b['final_document']
        x = normalize([q['payload'] for q in a['provider_requests']], a)
        y = normalize([q['payload'] for q in b['provider_requests']], b)
        if x != y:
            changed.append({'task_id': a['task_id'], 'surface': 'provider payload'})
        if normalize(a['tool_results'], a) != normalize(b['tool_results'], b):
            changed.append({'task_id': a['task_id'], 'surface': 'actual operation result'})
    audit = json.loads((pool / 'audit_v1.json').read_text())
    assert audit['all_operational_audits_pass'] and audit['scripted_requests'] == 96
    report = {'passed': not changed, 'cases': 48, 'scripted_requests': 96, 'model_requests': 0,
        'normalizations': ['The per-run private workspace prefix, preserving every relative task/home path.', 'Scripted tool-call IDs, consistently alpha-renamed across actual provider history.', 'Only the host-generated Conversation started calendar-date line. No task dates or product versions normalized.'],
        'changed_surfaces': changed, 'all_golden_documents_identical': True,
        'baseline_raw_sha256': sha(baseline / 'raw.jsonl'), 'release_raw_sha256': sha(pool / 'raw.jsonl'),
        'plan_sha256': sha(args.plan), 'bridge_auditor_sha256': sha(__file__),
        'scope': 'Version-only package metadata bridge. Actual active/completed Hermes provider payloads, operation results and golden documents match the prior full CPU control. No product version, schema, prompt wording, sampler or result wording normalization. No new model accuracy score; three-seed live evidence retains its exact source/version history.'}
    destination.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k in ['passed', 'cases', 'changed_surfaces']}, indent=2))
    assert not changed, 'Hold publication: model-visible parity changed'


if __name__ == '__main__':
    main()
