"""Audit the direct-endpoint smoke without making inference requests."""
import hashlib
import json
from pathlib import Path
import urllib.request

import hermes_full as host

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'bench/sensenova_loop_9b_q8_hermes_direct_v1_20261130_plan.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    plan = json.loads(PLAN.read_text())
    pool = ROOT / plan['result']
    destination = pool / 'audit_v1.json'
    assert not destination.exists(), 'Never overwrite evidence'
    assert (pool / 'plan.json').read_bytes() == PLAN.read_bytes()
    for file, digest in {**plan['source_sha256'], **plan['host_sha256'], **plan['fixture_sha256']}.items():
        assert sha(ROOT / file) == digest, file
    assert sha(plan['binary']) == plan['binary_sha256']
    endpoint = plan['endpoint'].removesuffix('/v1')
    assert json.load(urllib.request.urlopen(endpoint + '/props', timeout=8)) == plan['runtime']
    assert all(not s['is_processing'] for s in json.load(urllib.request.urlopen(endpoint + '/slots', timeout=8)))
    row = json.loads((pool / 'raw.json').read_text())
    raw = row['raw']
    task = host.load_tasks()[plan['task']]
    before = host.read_text(ROOT / task['fixture'])
    assert host.grade_row(task, raw, before, raw['final_document']) == ('correct', None)
    assert hashlib.sha256(raw['final_document'].encode()).hexdigest() == raw['final_sha256']
    assert raw['exit_code'] == 0 and raw['error'] is None
    assert row['check']['status'] == 'clean' and not row['check']['written']
    requests = [t for t in raw['trace'] if t['event'] == 'request']
    assert len(requests) == 2
    assert [r['tools'] for r in requests] == [['tool_search', 'tool_describe', 'tool_call'], []]
    assert all(r['seed'] == 147 and r['max_tokens'] == 4096 and r['parallel_tool_calls'] is False for r in requests)
    assert len(raw['tool_calls']) == len(raw['tool_results']) == 1
    assert raw['tool_calls'][0]['function'] == {'name': 'list_append_target', 'arguments': '{}'}
    result = raw['tool_results'][0]
    assert not result['is_error'] and result['details']['validated']
    assert result['details']['hash'] == raw['final_sha256']
    args = result['details']['resolvedArguments']
    assert args == {'list': {'heading': 'Nested and mixed lists > Asterisk markers, four-space indent', 'ordinal': 0}, 'text': 'beta-three', 'after': 'beta-two'}
    expected = 'Inserted "beta-three" after "beta-two" in list "Nested and mixed lists > Asterisk markers, four-space indent" (list ordinal 0).'
    assert raw['final_content'] == expected
    assert ''.join(e.get('text', '') for e in raw['events'] if e['type'] == 'text').strip() == expected
    report = {
        'passed': True, 'auditor_model_requests': 0, 'traced_provider_requests': 2,
        'raw_sha256': sha(pool / 'raw.json'), 'plan_sha256': sha(PLAN),
        'auditor_sha256': sha(__file__), 'source_host_fixture_binary_pins_match': True,
        'runtime_unchanged_and_idle': True, 'golden_reproduced': True, 'checker_clean': True,
        'factual_review': {'resolved': True, 'accurate_claims': True,
            'reviewer': 'One unblinded operator; mechanical assertions are separate, not independent human adjudication.',
            'notes': 'Final item, anchor, full list heading and list ordinal match executed arguments and golden bytes.'},
        'scope': 'One extra repeat through the actual CLI and direct model endpoint, without recording proxy. Native traces show two requests; no HTTP payload or transport-retry audit is claimed. Not new unique-task coverage or full qualification.'}
    destination.write_text(json.dumps(report, indent=2) + '\n')
    print('Direct endpoint smoke audit passed')


if __name__ == '__main__':
    main()
