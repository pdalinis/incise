"""Post-seal descriptive V36 timing audit; no inference or outcome changes.

This reads the completed public diagnostic and independently sealed transport
facts. It does not estimate counterfactual latency or authorize another run.
"""
import argparse
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def audit(out, directory, proof_dir):
    facts = directory / 'facts-sealed.json'
    policies = directory / 'policy-sealed.json'
    analysis = load(directory / 'analysis.json')
    assert analysis['facts_sha256'] == sha(facts)
    assert analysis['policy_sha256'] == sha(policies)
    assert load(policies)['facts_sha256'] == sha(facts)
    proof_path = proof_dir / 'proof.json'
    proof = load(proof_path)
    assert analysis['transport_proof_sha256'] == sha(proof_path)
    assert not proof['partials'] and not proof['non_generation_api_errors']
    verified = {(r['seed'], r['task_id'], r['condition']): r for r in proof['rows']}
    observations = []
    for row in load(out / 'cohort.json')['rows']:
        key = row['seed'], row['task_id'], row['condition']
        checked = verified[key]
        trace = Path(row['trace_dir'])
        assert checked['requests'] == row['model_requests']
        assert checked['native_full8192_with4096_reserve_fits']
        assert checked['normal8192_all_requests'] and row['all_normal8192']
        previous = None
        requests = []
        for response in checked['response_facts']:
            tag = response['tag']
            request = load(trace / f'request-{tag}.json')
            raw = load(trace / f'raw-{tag}.json')
            assert raw['status'] == 200
            chunks = [json.loads(line[6:]) for line in raw['wire'].splitlines()
                      if line.startswith('data: {')]
            timed = [chunk for chunk in chunks if 'timings' in chunk]
            assert len(timed) == 1
            end = timed[0]
            assert end['timings'] == response['timings']
            assert end['usage'] == response['usage']
            tools = {t['function']['name']: t['function'] for t in request['tools']}
            system = [m for m in request['messages'] if m['role'] in ('system', 'developer')]
            current = dict(tools=tools, system=system)
            changes = {} if previous is None else dict(
                added=sorted(tools.keys() - previous['tools'].keys()),
                removed=sorted(previous['tools'].keys() - tools.keys()),
                changed=sorted(k for k in tools.keys() & previous['tools'].keys()
                               if canonical(tools[k]) != canonical(previous['tools'][k])),
                system_changed=system != previous['system'])
            t = end['timings']
            assert end['usage']['prompt_tokens'] == t['prompt_n'] + t['cache_n']
            requests.append(dict(tag=tag, tool_count=len(tools),
                tools_sha256=hashlib.sha256(canonical(request['tools']).encode()).hexdigest(),
                system_sha256=hashlib.sha256(canonical(system).encode()).hexdigest(),
                transition=changes, timings=t, usage=end['usage'],
                request_sha256=sha(trace / f'request-{tag}.json'), raw_sha256=sha(trace / f'raw-{tag}.json')))
            previous = current
        assert len(requests) == row['model_requests']
        prompt_s = sum(r['timings']['prompt_ms'] for r in requests) / 1000
        generation_s = sum(r['timings']['predicted_ms'] for r in requests) / 1000
        result = load(trace / 'result.json')
        observations.append(dict(task_id=row['task_id'], condition=row['condition'],
            category=row['category'], seed=row['seed'], inclusive_s=row['inclusive_s'],
            setup_s=result['setup_s'], prompt_s=prompt_s, generation_s=generation_s,
            inclusive_residual_s=row['inclusive_s'] - prompt_s - generation_s,
            requests=requests))
    assert sum(len(r['requests']) for r in observations) == proof['byte_audited_requests'] == 120
    return dict(schema_version=36, study='lfm3-simple-navigation-control-v36-posthoc',
        benchmark_impact='Replay/audit only; no model-facing or executor change.',
        cohort_sha256=sha(out / 'cohort.json'), analysis_sha256=sha(directory / 'analysis.json'),
        facts_sha256=sha(facts), policy_sha256=sha(policies), transport_proof_sha256=sha(proof_path),
        audit_script_sha256=sha(Path(__file__)), observations=observations,
        limitation='Post-seal descriptive observations. Menus, history length, selected actions and task states co-vary; no causal cache or counterfactual speed claim. Residual includes setup, tool execution, transport and cleanup; server timings are not complete workflow latency. All original outcomes and gates remain unchanged.',
        release_qualified=False, product_promoted=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--proof-dir', type=Path, required=True)
    parser.add_argument('--dest', type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.out, args.directory, args.proof_dir)
    with args.dest.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'attempts': len(result['observations']),
                      'requests': sum(len(r['requests']) for r in result['observations'])}))
