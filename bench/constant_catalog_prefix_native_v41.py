"""Diagnostic native dispositions. Unverified identity is never a parser pass.

The verifier below is a literal frozen-body copy with declared provenance and
failed-native reporting changes; capture and mutation checks remain intact.
"""
import json
import math
from pathlib import Path
import subprocess


def json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isfinite(left) and math.isfinite(right) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(json_equal(value, right[key]) for key, value in left.items())
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(json_equal(a, b) for a, b in zip(left, right))
    return type(left) is type(right) and left == right


def classify_native(cases, parsed):
    assert isinstance(cases, list) and cases and isinstance(parsed, list)
    assert len(cases) == len(parsed), 'Native probe lost or added a case.'
    identifiers = [case['id'] for case in cases]
    assert all(isinstance(value, str) and value for value in identifiers)
    assert len(set(identifiers)) == len(identifiers), 'Duplicate native input identity.'
    failures = []
    for case, result in zip(cases, parsed):
        assert isinstance(result, dict) and result.get('id') == case['id'], 'Native result order or identity changed.'
        if 'error' in result:
            assert set(result) == {'id', 'error'} and isinstance(result['error'], str) and result['error']
            failures.append(dict(id=case['id'], kind='native-parser-exception', error=result['error'], verified=False))
        else:
            assert set(result) == {'id', 'tool_calls', 'content', 'reasoning_content', 'same_calls_as_delivered', 'raw_has_tool_marker'}
            assert isinstance(result['tool_calls'], list)
            assert isinstance(result['content'], str) and isinstance(result['reasoning_content'], str)
            assert type(result['same_calls_as_delivered']) is bool and type(result['raw_has_tool_marker']) is bool
            equivalent = json_equal(result['tool_calls'], case['delivered_calls'])
            assert result['same_calls_as_delivered'] is equivalent, 'Native comparison flag contradicts the compared calls.'
            if not equivalent:
                failures.append(dict(id=case['id'], kind='native-call-identity-mismatch', verified=False))
    return failures


def annotate_rows(rows, failures):
    keys = [(row['task_id'], row['condition']) for row in rows]
    assert len(set(keys)) == len(keys)
    for failure in failures:
        assert sum(failure['id'].startswith(f'{task}/{arm}/') for task, arm in keys) == 1
    for row in rows:
        selected = [failure for failure in failures if failure['id'].startswith(f"{row['task_id']}/{row['condition']}/")]
        row['effects']['native_identity_failures'] = selected
        row['effects']['native_identity_verified'] = not selected


def enforce_native_policy(proof, mapping, judgments):
    checked = {(row['task_id'], row['condition']): row for row in proof['rows']}
    assert len(checked) == len(mapping)
    assert set(checked) == {(item['row']['task_id'], item['row']['condition']) for item in mapping.values()}
    assert set(judgments) == set(mapping)
    for identifier, item in mapping.items():
        row = checked[item['row']['task_id'], item['row']['condition']]
        effects = row['effects']
        assert isinstance(effects['native_identity_failures'], list)
        assert effects['native_identity_verified'] is (not effects['native_identity_failures'])
        if not effects['native_identity_verified']:
            assert judgments[identifier]['history_and_source_bindings'] is False, 'Failed native identity cannot be marked verified provenance.'


def verify(r,out,dest,stage):
    ROOT,PROBE,study,bindings,audit = r.ROOT,r.PROBE,r.study,r.bindings,r.audit
    load,save,sha,stage_rows = r.load,r.save,r.sha,r.stage_rows
    reconstruct,runtime_payload,events_from = r.reconstruct,r.runtime_payload,r.events_from
    from constant_catalog_original_effects_v41 import verify_trace
    cohort,work,pack=stage_rows(out,stage)
    dest.mkdir(mode=0o700)
    original={str(p.relative_to(work/'snapshot')):p.read_bytes()for p in(work/'snapshot').rglob('*')if p.is_file()}
    cases=[];rows=[];partials=[];api_errors=[];count=0
    for row in cohort['rows']:
        trace=Path(row['trace_dir']);data=load(trace/'result.json');request=load(trace/'input.json')
        assert request['mode']=='live' and request['endpoint']=='http://127.0.0.1:8082/v1'
        assert all(k not in request for k in('mockCalls','prefixCalls','prefixCount','rubric','expected_files','goldens','tasks'))
        assert data['cpu_scripted']is False and data['scripted_prefix_requests']==0
        assert data['model_requests']==data['recorded_requests']==row['recorded_requests']==row['model_requests']
        assert row['files']==data['final_files']
        assert load(trace/'cleanup.json')['idle']is True
        state,steps=reconstruct(trace,original)
        effects=verify_trace(work,row)
        messages=load(trace/'sdk-messages.json')
        # The final tool result of a capped/aborted attempt may never be sent
        # to another native request. Check every history that was admitted;
        # do not invent a continuation to obtain delivery coverage.
        identity=bindings.context_checks(trace,messages,stamped=True,required_comment=True,constant_catalog=row['condition']=='candidate',require_delivery=False)
        delivered_ids={m['tool_call_id'] for f in trace.glob('request-*.json') for m in load(f)['messages'] if m['role']=='tool'}
        instruction_results=[m for m in messages if m['role']=='toolResult' and not m.get('isError') and isinstance((m.get('details')or{}).get('instructions'),list) and m['toolCallId']in delivered_ids]
        refs=bindings.reference_checks(trace,messages)if instruction_results else dict(full_instruction_entries=0,referenced_instruction_entries=0,no_instruction_callback_admitted=True)
        tags=[f'{n:04d}'for n in range(1,data['recorded_requests']+1)]
        assert[f.stem.removeprefix('request-')for f in sorted(trace.glob('request-*.json'))]==tags
        assert[f.stem.removeprefix('audit-')for f in sorted(trace.glob('audit-*.json'))]==tags
        budget=subprocess.run([str(Path(study.shutil.which('node')).resolve()),str(ROOT/'bench/wiki_sdk_budget_v2.mjs'),'replay',str(trace)],capture_output=True,text=True,check=True)
        assert json.loads(budget.stdout)==load(trace/'independent-budget.json')
        timings=[]
        for tag in tags:
            q=load(trace/f'request-{tag}.json');record=load(trace/f'audit-{tag}.json');assert record['tag']==tag
            runtime_payload(q,row['seed'])
            complete,body=audit.classify(record);count+=1
            raw_path=trace/f'raw-{tag}.json';cp_path=trace/f'turn-{tag}/checkpoint.json'
            if record['status']not in(None,200):
                assert tag==tags[-1] and record['terminal']=='eof'
                api_errors.append(dict(trace=str(trace),tag=tag,status=record['status'],body_sha256=record['body_sha256']))
                continue
            if complete:
                assert raw_path.is_file()and cp_path.is_file()
                raw=load(raw_path);assert raw['status']==200 and raw['wire'].encode()==body and len(raw['slots'])==1
                runtime_payload(q,row['seed'],raw['slots'])
                assert not raw['slots'][0]['is_processing']
                m=load(cp_path)['message'];calls=[dict(name=p['name'],arguments=p.get('arguments',{}))for p in m.get('content',[])if p.get('type')=='toolCall']
                cases.append(dict(id=f"{row['task_id']}/{row['condition']}/{tag}",payload=q,raw=raw['slots'][0]['generated'],delivered_calls=calls))
                terminal=[e for e in events_from(body)if'timings'in e]
                assert len(terminal)==1
                t,u=terminal[0]['timings'],terminal[0]['usage']
                assert u['prompt_tokens']==t['prompt_n']+t['cache_n']
                assert u['completion_tokens']==t['predicted_n'] and u['total_tokens']==u['prompt_tokens']+u['completion_tokens']
                assert u['prompt_tokens_details']['cached_tokens']==t['cache_n']
                assert all(math.isfinite(t[k])and t[k]>=0 for k in('prompt_ms','predicted_ms'))
                if tag==tags[0]:assert t['cache_n']==0
                timings.append(dict(tag=tag,timings=t,usage=u))
            else:
                assert tag==tags[-1] and(row['timed_out']or row['capped'])
                previous=trace/f'turn-{int(tag)-1:04d}/checkpoint.json'
                before=load(previous)['files']if previous.is_file()else load(trace/'initial-files.json')
                assert data['final_files']==before
                if cp_path.is_file():
                    cp=load(cp_path);assert cp['files']==before and not cp.get('tool_results') and not any(p.get('type')=='toolCall'for p in cp['message'].get('content',[]))
                partials.append(dict(trace=str(trace),tag=tag,terminal=record['terminal'],observed_bytes=len(body),body_sha256=record['body_sha256']))
        # Full allowance and actual native context fit are distinct from an
        # estimator replay. Clamped requests remain valid observed outcomes.
        native_fit=all(t['usage']['prompt_tokens']+8192+4096<=32768 for t in timings)
        rows.append(dict(task_id=row['task_id'],condition=row['condition'],requests=len(tags),whole_file_frames=len(steps),budget=json.loads(budget.stdout),effects=effects,identity=identity,instruction_references=refs,response_facts=timings,native_full8192_with4096_reserve_fits=native_fit,normal8192_all_requests=all(load(trace/f'request-{tag}.json')['max_tokens']==8192 for tag in tags)))
    props=load(out/'server-props.json');config={k:props[k]for k in('chat_template','bos_token','eos_token')};config['cases']=cases
    save(dest/'parser-input.json',config)
    assert sha(PROBE)==study.PROBE_SHA
    p=subprocess.run([str(PROBE),str(dest/'parser-input.json')],capture_output=True,text=True,check=True)
    (dest/'parser-output.json').write_text(p.stdout);(dest/'parser-stderr.txt').write_text(p.stderr)
    parsed=json.loads(p.stdout)
    native_failures=classify_native(cases,parsed)
    annotate_rows(rows,native_failures)
    proof=dict(stage=stage,stage_sha256=sha(out/f'stage-{stage}.json'),manifest_sha256=sha(out/'manifest.json'),script_sha256=sha(Path(__file__)),effect_helper_sha256=sha(Path(r.__file__).with_name('constant_catalog_original_effects_v41.py')),binding_helper_sha256=sha(Path(bindings.__file__)),original_verifier_sha256=sha(Path(r.__file__)),original_full_verifier_passed=False,native_identity_all_verified=not native_failures,native_identity_verified_cases=len(cases)-len(native_failures),native_identity_failures=native_failures,byte_audited_requests=count,actual_complete_native_parser_cases=len(cases),partials=partials,non_generation_api_errors=api_errors,rows=rows,
               scope='Diagnostic captured byte/runtime/effect evidence with explicit failed native identity and unusable inspection addresses. Original strict verifier did not pass. No user-intent or release judgment.')
    save(dest/'proof.json',proof)
    print(json.dumps({k:v for k,v in proof.items()if k not in('rows','partials','non_generation_api_errors','native_identity_failures')},indent=2))
