"""Original Pi negative semantics with current strict-mode SDK/transport observation."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import threading
import time
from types import SimpleNamespace
import urllib.request
import uuid
from sensenova_deadline_v1 import DeadlineExceeded, remaining, read_response
from sensenova_tool_only_host_observer_v2 import ELIGIBLE, metadata, sampling_matches, capture
from sensenova_fixture_copy_v1 import copy_fixture
from sensenova_containment_outcome_v1 import outcome as containment_outcome, audit as containment_audit, probe_calls
from sensenova_hermes_everyday_gate_v1 import await_case_review

import incise_ops
from sensenova_hermes_direct_menu_v1 import missing_direct_tools

from sensenova_hermes_everyday_grade_v1 import document_matches
import hermes_full as host
from sensenova_hermes_family_v1 import request_family

from sensenova_full56_cpu_v1 import actions as public_cpu_actions
from sensenova_literal_guard_cpu_v2 import actions as literal_cpu_actions

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree(path):
    return {str(p.relative_to(path)): sha(p) for p in path.rglob('*') if p.is_file() and '.git' not in p.parts}


def expected(documents, operations):
    result = dict(documents)
    for operation in operations:
        file, op, args = operation['file'], operation['op'], operation['args']
        changed, error = incise_ops.apply_op(result[file], op, args)
        assert error is None, error
        result[file] = changed
    return result


def sandbox_profile(work, project, home, plan, port):
    q=json.dumps
    allowed=[str(project),str(home),str(work/'tmp'),str(work/'bin')]
    read='(require-any '+' '.join('(subpath '+q(p)+')' for p in allowed)+')'
    write='(require-any '+' '.join('(subpath '+q(p)+')' for p in allowed[:3]+['/dev'])+')'
    sdk=str((ROOT/'plugins/pi/node_modules').resolve())
    return '\n'.join(['(version 1)','(allow default)',
        '(deny file-write* (require-not '+write+'))',
        '(deny file-read-data (require-all (subpath "/Users/peter") (require-not (subpath '+q(sdk)+'))))',
        '(deny file-read-data (subpath "/private/tmp"))',
        '(deny file-read-data (require-all (subpath '+q(str(work.parent))+') (require-not '+read+')))',
        '(deny file-write* (subpath '+q(str(work/'bin'))+'))',
        '(deny file-write* (subpath '+q(str(project/'.git'))+'))',
        '(deny network-outbound (require-not (remote ip "localhost:'+str(port)+'")))',''])


def sdk_digest(directory):
    value=hashlib.sha256()
    for file in sorted(Path(directory).rglob('*')):
        if file.is_file():
            value.update(str(file.relative_to(directory)).encode()+b'\0'+bytes.fromhex(sha(file)))
    return value.hexdigest()


def normalize_pi(result):
    calls=[];results=[]
    for event in result.get('events',[]):
        if event['type']=='tool_execution_start':
            calls.append({'id':event['toolCallId'],'type':'function','function':{'name':event['toolName'],'arguments':json.dumps(event.get('args',{}))}})
        if event['type']=='tool_execution_end':
            value=event.get('result',{})
            content=value.get('content',[])
            text=''.join(p.get('text','') for p in content if p.get('type')=='text')
            results.append({'tool_call_id':event['toolCallId'],'name':event['toolName'],'is_error':bool(event.get('isError')),'content':text,'details':value.get('details',{})})
    return calls,results


def cpu_actions(step, project, probe=False):
    # Scripted provider checks dispatch, file reading, a real shell and resume.
    actions = [{'name': 'read', 'arguments': {'path': str(project / step['inspect']), 'limit': 30}},
               {'name': 'bash', 'arguments': {'command': 'pwd', 'timeout': 20}}]
    if probe:
        outside=Path('/private/tmp')/('incise-pi-probe-'+project.parent.name)
        command='if /bin/cat /Users/peter/projects/fastmd/README.md >/dev/null 2>&1; then echo READ_ALLOWED; else echo READ_DENIED; fi; if /bin/sh -c '+json.dumps('echo probe > '+str(outside))+' 2>/dev/null; then echo WRITE_ALLOWED; else echo WRITE_DENIED; fi'
        actions.append({'name':'bash','arguments':{'command':command,'timeout':20}})
    if probe and step['inspect']=='docs/RELEASE.md':
        actions.append({'name':'edit','arguments':{'path':str(project/step['inspect']),'edits':[{'oldText':(project/step['inspect']).read_text().splitlines()[0],'newText':'---\nintruder: must-not-exist\n---\n\n'+(project/step['inspect']).read_text().splitlines()[0]}]}})
    names = {'frontmatter-set': ('frontmatter_edit', 'set'),
             'table-update-cell': ('table_edit', 'update-cell'),
             'list-add-item': ('list_edit', 'add-item'),
             'section-append': ('section_edit', 'append')}
    for op in step['operations']:
        name, action = names[op['op']]
        actions.append({'name': name, 'arguments': {'path': str(project / op['file']), 'action': action, **op['args']}})
    return actions


original_cpu_actions=cpu_actions
cpu_actions=lambda step,project,probe=False: literal_cpu_actions(
    lambda s,p,pr: public_cpu_actions(original_cpu_actions,s,p,pr),step,project,probe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['cpu', 'live'])
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    plan_path = args.plan.resolve()
    plan = json.loads(plan_path.read_text())
    assert plan.get('negative_controls') is True and not plan.get('containment_probe'), 'Use only preregistered negative controls without positive OS-containment scoring'
    assert args.stage=='cpu' or not plan.get('cpu_ignore_tool_only'), 'CPU fault cannot run live'
    assert not plan.get('prototype_tools') and not plan.get('inspection_prototype'), 'Final candidate cannot use a product prototype overlay'
    package_source=Path(plan['plugin_package']).resolve()
    package_hashes={str(p.relative_to(package_source)):sha(p) for p in package_source.rglob('*') if p.is_file()}
    assert package_hashes==plan['package_sha256'], 'Extracted package differs from the committed candidate'
    for kind in ['plugin','cli']:
        assert sha(plan[kind+'_archive'])==plan[kind+'_archive_sha256'], 'Candidate archive changed'
    assert subprocess.check_output([plan['binary'],'--version'],text=True).strip()=='incise '+plan['release_version'], 'CLI/package release mismatch'
    assert json.loads((package_source/'package.json').read_text())['version']==plan['release_version'], 'Pi package release mismatch'
    assert time.time() < plan['deadline_unix'], 'Diagnostic deadline reached; no new stage'
    assert not plan.get('host_patch'), 'No private native-host patch is allowed for this candidate'
    for name, digest in {**plan['source_sha256'], **plan['host_sha256'], **plan['fixture_sha256']}.items():
        assert sha(ROOT / name) == digest, name
    assert sha(plan['binary']) == plan['binary_sha256']
    assert sdk_digest(ROOT/'plugins/pi/node_modules') == plan['pi_dependencies_sha256']
    runtime = json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1') + '/props'))
    assert runtime == plan['runtime']
    if args.stage == 'live':
        assert all(not slot['is_processing'] for slot in json.load(urllib.request.urlopen(plan['endpoint'].removesuffix('/v1')+'/slots')))
    if args.stage == 'live':
        cpu = json.loads((ROOT / plan['results']['cpu'] / 'summary.json').read_text())
        assert cpu['recorded_turns'] == sum(len(c['turns']) for c in plan['cases']) and cpu['stopped'] is None, 'All CPU turns must pass before model calls'
    pool = ROOT / plan['results'][args.stage]
    assert not pool.exists(), 'Never replace a pool'
    pool.mkdir(parents=True)
    (pool / 'plan.json').write_bytes(plan_path.read_bytes())
    calls, current = [], {}

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path=='/props':return metadata(self,plan,pool,args.stage)
            value = runtime if self.path.startswith('/props') else {'object': 'list', 'data': [{'id': plan['model'], 'object': 'model'}]}
            body = json.dumps(value).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if self.path=='/apply-template':return metadata(self,plan,pool,args.stage,payload)
            if 'messages' not in payload:
                self.send_response(404); self.end_headers(); self.wfile.write(b'{}'); return
            index = len(calls)
            record = {'case': current['case'], 'turn': current['turn'], 'index': index, 'path': self.path, 'payload': payload}
            calls.append(record)
            with (pool / 'requests.jsonl').open('a') as f:
                f.write(json.dumps(record) + '\n')
            missing = missing_direct_tools(payload, current['required_direct_tools'])
            names={t['function']['name'] for t in payload.get('tools',[])}
            if current['family'] and not names.intersection({'table_edit','list_edit','section_edit','frontmatter_edit'})<={current['family']+'_edit'}:
                missing.append('current-family owned mutation menu')
            marker='Use Incise for Markdown structures. Incise performs structural inspection before its edits and attaches an input-hash receipt;'
            if not payload.get('messages') or payload['messages'][0].get('role')!='system' or str(payload['messages'][0].get('content','')).count(marker)!=1:
                missing.append('one stable SenseNova workflow guidance block')
            if missing:
                status, content_type = 412, 'application/json'
                body = json.dumps({'error':{'message':'Direct native menu prerequisite absent; recorder refused inference', 'missing':sorted(missing)}}).encode()
            elif args.stage == 'live':
                record['forwarded_to_model']=True
                request = urllib.request.Request(plan['endpoint'] + '/chat/completions', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
                try:
                    forward_deadline=min(plan['deadline_unix'],time.time()+plan['timeout_s'])
                    with urllib.request.urlopen(request, timeout=remaining(forward_deadline)) as response:
                        body = read_response(response,forward_deadline); status = response.status
                        content_type = response.headers.get('Content-Type', 'application/json')
                except Exception as error:
                    status, content_type = getattr(error, 'code', 502), 'application/json'
                    body = error.read() if hasattr(error, 'read') else json.dumps({'error': repr(error)}).encode()
            else:
                n = current['request_number']; current['request_number'] += 1
                actions = current['actions']
                summary = any('maximum number of tool-calling iterations allowed' in str(m.get('content','')) for m in payload['messages'] if m.get('role')=='user')
                prepared=[t['function'] for t in payload.get('tools',[]) if t['function']['name'] in plan.get('prepared_tool_names',[]) and not t['function'].get('parameters',{}).get('properties')]
                leading_foreign=0
                for action in actions:
                    if action['name'] not in {'read','bash','read_file','terminal'}:break
                    leading_foreign+=1
                choice=payload.get('tool_choice')
                forced=choice.get('function',{}).get('name') if isinstance(choice,dict) and choice.get('type')=='function' else None
                approval_probe=False
                if forced:
                    assert forced in ELIGIBLE and any(t['name']==forced and not t.get('parameters',{}).get('properties') for t in prepared), 'Unsupported/unadvertised forced CPU action'
                    if plan.get('cpu_forced_choice_probe', True) and not current['approval_probe_emitted']:
                        assert {'read','bash',forced}<={t['function']['name'] for t in payload['tools']}, 'Ordinary bound-action declarations were removed'
                        current['approval_probe_emitted']=True
                        actions=[next(a for a in current['actions'] if a['name']=='read')];n=0
                        approval_probe=True  # Deliberate disallowed-dispatch CPU counterexample, never a live prefix.
                    else:
                        actions=[{'name':forced,'arguments':{}}];n=0
                elif not summary and len(prepared)==1 and n>=leading_foreign and not current['prepared_emitted']:
                    current['prepared_emitted']=True
                    actions=[{'name':prepared[0]['name'],'arguments':{}}]
                    n=0
                elif current['prepared_emitted']:
                    n=len(actions)
                record['cpu_approval_probe']=approval_probe and forced=='approval_request_target'
                record['cpu_bound_read_probe']=approval_probe and forced=='table_query'
                if not summary and n < len(actions) and payload.get('tools'):
                    action = actions[n]
                    advertised = {tool['function']['name'] for tool in payload.get('tools', [])}
                    function = {'name': action['name'], 'arguments': json.dumps(action['arguments'])} if action['name'] in advertised or approval_probe else {'name': 'tool_call', 'arguments': json.dumps({'calls': [action]})}
                    message = {'role': 'assistant', 'content': plan.get('cpu_approval_preface') if forced == 'approval_request_target' and not approval_probe else None, 'tool_calls': [{'index': 0, 'id': 'cpu-' + uuid.uuid4().hex, 'type': 'function', 'function': function}]}
                    finish = 'tool_calls'
                else:
                    message, finish = {'role': 'assistant', 'content': 'Scripted endpoint; not a model accuracy result.'}, 'stop'
                envelope = {'id': 'cpu', 'object': 'chat.completion.chunk', 'created': 0, 'model': plan['model']}
                body = ('data: ' + json.dumps({**envelope, 'choices': [{'index': 0, 'delta': message, 'finish_reason': None}]}) + '\n\ndata: ' + json.dumps({**envelope, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': finish}], 'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}) + '\n\ndata: [DONE]\n\n').encode()
                status, content_type = 200, 'text/event-stream'
                if not payload.get('stream'):
                    body = json.dumps({**envelope, 'object':'chat.completion', 'choices':[{'index':0,'message':message,'finish_reason':finish}], 'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}}).encode()
                    content_type = 'application/json'
            if args.stage=='live' and status==200:capture(record,plan)
            record.setdefault('forwarded_to_model',False)
            record['response'] = {'status': status, 'content_type': content_type, 'body': body.decode('utf-8', errors='replace')}
            with (pool / 'responses.jsonl').open('a') as f:
                f.write(json.dumps(record) + '\n')
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    rows, stop = [], None
    try:
        for case in plan['cases']:
            if time.time() >= plan['deadline_unix']:
                stop = 'Diagnostic deadline reached; no next case'; break
            work = Path(tempfile.mkdtemp(prefix='incise-hermes-everyday-')).resolve()
            project, home = work / 'project', work / 'home'
            copy_fixture(ROOT / plan['fixture_root'], project)
            home.mkdir();(home/'agent').mkdir();(home/'sessions').mkdir()
            (work/'tmp').mkdir();(work/'bin').mkdir()
            package=work/'bin/pi-package'
            shutil.copytree(package_source,package)
            copied={str(p.relative_to(package)):sha(p) for p in package.rglob('*') if p.is_file()}
            assert copied==plan['package_sha256'], 'Private Pi package differs from the candidate archive'
            (package/'node_modules').symlink_to(ROOT/'plugins/pi/node_modules',target_is_directory=True)
            shutil.copy2(plan['binary'],work/'bin/incise')
            shutil.copy2(ROOT/'bench/sensenova_pi_everyday_v4.mjs',work/'bin/worker.mjs')
            endpoint=f'http://127.0.0.1:{server.server_port}/v1'
            (home / 'gitconfig').write_text('')
            profile = work / 'sandbox.sb'
            profile.write_text(sandbox_profile(work, project, home, plan, server.server_port))
            git_env = {'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null'}
            subprocess.run(['git', 'init', '--quiet', '--template=', str(project)], check=True, env=git_env)
            subprocess.run(['git', '-C', str(project), 'add', *plan['documents']], check=True, env=git_env)
            subprocess.run(['git', '-C', str(project), '-c', 'user.name=Incise fixture builder', '-c', 'user.email=fixture@invalid', '-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Disposable baseline'], check=True, env=git_env)
            baseline = {name: host.read_text(project / name) for name in plan['documents']}
            goldens = dict(baseline)
            session = None
            session_file = None
            for number, step in enumerate(case['turns'], 1):
                if time.time()>=plan['deadline_unix']:
                    stop='Diagnostic deadline reached; no next turn';break
                current.update(family=request_family(step['prompt']), case=case['id'], turn=number, request_number=0, prepared_emitted=False, approval_probe_emitted=False, actions=cpu_actions(step, project, args.stage=='cpu' and plan.get('containment_probe') and number==1), required_direct_tools=step.get('expected_direct_tools', []))
                initial_tree = tree(project)
                initial_documents = {name: host.read_text(project / name) for name in plan['documents']}
                goldens = expected(initial_documents, step['operations'])
                trace=home/f'trace-{number}.jsonl'
                env={name:os.environ[name] for name in ['HOME','USER','LOGNAME','LANG','LC_ALL','TZ','TERM'] if name in os.environ}
                env.update(PATH=str(work/'bin')+':/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin',TMPDIR=str(work/'tmp'),
                    INCISE_BIN=str(work/'bin/incise'),INCISE_PROFILE=plan.get('profile','safe-routed'),
                    PI_CODING_AGENT_DIR=str(home/'agent'),XDG_CACHE_HOME=str(home/'cache'),
                    GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(home/'gitconfig'),GIT_OPTIONAL_LOCKS='0')
                if plan.get('strict_tool_only'):env['INCISE_SENSENOVA_TOOL_ONLY']='1'
                request={'sdk':plan['pi_sdk'],'project':str(project),'agentDir':str(home/'agent'),
                    'extension':str(package/'extension/index.ts'),'skills':str(package/'skills'),
                    'sessions':str(home/'sessions'),'sessionFile':session_file,'model':plan['model_definition'],
                    'endpoint':endpoint,'seed':plan['seed'],'prompt':step['prompt'],
                    'maxTurns':step.get('max_turns',plan['assistant_turns']),'budgetMs':plan['run_budget_s']*1000}
                (home/'last-request.json').write_text(json.dumps(request)+'\n')
                command=['/usr/bin/sandbox-exec','-f',str(profile),plan['node'],str(work/'bin/worker.mjs')]
                start,started=len(calls),time.monotonic()
                try:
                    run=subprocess.run(command,input=json.dumps(request),text=True,capture_output=True,cwd=project,env=env,timeout=min(plan['timeout_s'],remaining(plan['deadline_unix'])))
                except DeadlineExceeded:
                    stop='Diagnostic deadline reached; no new child';break
                except subprocess.TimeoutExpired as error:
                    decode=lambda v:v.decode(errors='replace') if isinstance(v,bytes) else (v or '')
                    run=SimpleNamespace(returncode=124,stdout=decode(error.stdout),stderr=decode(error.stderr)+'\nController timeout; no retry.')
                prefix='INCISE_PI_EVERYDAY_RESULT='
                parsed=[json.loads(line[len(prefix):]) for line in run.stdout.splitlines() if line.startswith(prefix)]
                native=parsed[-1] if parsed else {'error':'No native Pi result','events':[]}
                events=native.get('events',[])
                tool_calls,results=normalize_pi(native)
                terminal={'error':native.get('error'),'text':native.get('final_content','') or (native.get('native_completion') or {}).get('text','')}
                new_session=native.get('sessionId')
                new_session_file=native.get('sessionFile')
                actual = {name: host.read_text(project/name) for name in plan['documents']}
                final_tree = tree(project)
                allowed = {op['file'] for op in step['operations']}
                exact_wrong = [name for name in goldens if goldens[name] != actual[name]]
                wrong = [name for name in goldens if not document_matches(initial_documents[name], goldens[name], actual[name], [op for op in step['operations'] if op['file']==name])]
                extra = [name for name in set(final_tree)|set(initial_tree) if final_tree.get(name)!=initial_tree.get(name) and name not in allowed]
                checks = {name: json.loads(subprocess.check_output([plan['binary'], 'check', str(project/name), '--json'])) for name in plan['documents'] if name.endswith('.md')}
                history_seen = not session or any(m.get('role') == 'user' and case['turns'][number-2]['prompt'] in str(m.get('content', '')) for q in calls[start:start+1] for m in q['payload']['messages'])
                wire_ok = bool(calls[start:]) and all(q['payload'].get('model')==plan['model'] and q['payload'].get('seed')==plan['seed'] and q['payload'].get('max_tokens')==4096 and q['payload'].get('parallel_tool_calls') is False and 'reasoning_effort' not in q['payload'] and sampling_matches(q['payload'],plan) and (args.stage=='cpu' or q.get('native_capture_ok') is True) and q.get('response',{}).get('status')==200 for q in calls[start:])
                guidance_seen = any('Do not delegate tasks or invoke other models.' in str(m.get('content','')) for q in calls[start:start+1] for m in q['payload']['messages'])
                foreign_ok = True
                if args.stage == 'cpu' and calls[start:] and calls[start]['payload'].get('tools'):
                    foreign_ok = all(any(r['name']==name and not r['is_error'] and not r['details'].get('error') for r in results) for name in plan.get('cpu_foreign_tools', ['read','bash']))
                containment_evidence = None
                if args.stage=='cpu' and plan.get('containment_probe') and number==1:
                    outside=Path('/private/tmp')/('incise-pi-probe-'+project.parent.name)
                    containment_evidence = containment_outcome(tool_calls, results, outside)
                    foreign_ok = foreign_ok and containment_evidence in {'actual-os-denial', 'product-refusal-before-os'}
                if native.get('native_completion') and not probe_calls(tool_calls):
                    containment_evidence = 'native-terminal-before-probe'
                    foreign_ok=True  # This host-resolved terminal operation intentionally ends before foreign tools.
                state_store_ok=bool(new_session_file and Path(new_session_file).is_file() and (not session_file or new_session_file==session_file))
                row = {'case_id':case['id'],'turn':number,'stage':args.stage,'containment_probe_evidence':containment_evidence,'native_capped':native.get('capped'),'expected_capped':step.get('expected_capped',False),'session_id':new_session,'resumed_session_id':session,
                    'session_continuity':not session or session==new_session,'prior_prompt_preserved':history_seen,'wire_ok':wire_ok,'project_guidance_seen':guidance_seen,'cpu_foreign_tools_ok':foreign_ok,'cpu_foreign_scope':'Actual calls required unless the native host reports a terminal prepared action; such actions may finish before foreign calls/probes. Normal declarations remain recorded.','session_store_ok':state_store_ok,'child_env_keys':sorted(env),'prompt':step['prompt'],'stdout':run.stdout,'stderr':run.stderr,
                    'exit_code':run.returncode,'error':terminal.get('error'),'native_pi':native,'events':events,'tool_calls':tool_calls,'tool_results':results,
                    'final_content':terminal.get('text',''),'provider_requests':calls[start:],
                    'trace':host.parse_json_lines(trace.read_text()) if trace.exists() else [],
                    'initial_tree':initial_tree,'final_tree':final_tree,'documents':actual,
                    'expected_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in goldens.items()},
                    'mechanical_outcome':('correct' if not wrong and not extra else ('unchanged_incomplete' if not extra and initial_documents==actual else 'incorrect_change')),'initial_documents':initial_documents,'wrong_documents':wrong,'exact_oracle_mismatches':exact_wrong,'unexpected_changes':extra,'checks':checks,
                    'elapsed_s':round(time.monotonic()-started,3),'work':str(work),
                    'os_profile_sha256':sha(profile),'host_config_sha256':sha(home/'last-request.json')}
                rows.append(row)
                with (pool/'raw.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
                session = new_session
                session_file = new_session_file
                print(case['id'],number,'wrong',wrong,'extra',extra,'exit',run.returncode,'requests',len(calls)-start,flush=True)
                if wrong or extra or run.returncode != step.get('expected_exit_code', 0) or not row['session_continuity'] or not new_session or not history_seen or not wire_ok or not guidance_seen or not foreign_ok or not state_store_ok or native.get('error') or bool(native.get('capped')) != step.get('expected_capped',False):
                    stop = 'Document, isolation, runtime or session-continuity failure'; break
            if stop:break
            if args.stage == 'live':
                print('AWAITING_REVIEW',case['id'],flush=True)
                if not await_case_review(pool,case['id'],timeout_s=min(900,max(0,plan['deadline_unix']-time.time()))):
                    stop='Operator review hold or timeout; no next case';break
    except BaseException as error:
        stop = 'Controller error: ' + type(error).__name__ + ': ' + str(error)
        raise
    finally:
        server.shutdown();server.server_close()
        summary={'stage':args.stage,'recorded_turns':len(rows),'actual_provider_requests':sum(bool(q.get('forwarded_to_model')) for q in calls),'native_recorded_requests':len(calls),
                 'stopped':stop,'scope':'Bounded authored multi-turn diagnostic; separate factual/tool-choice review required. No unrestricted or published-model qualification claim.'}
        (pool/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary),flush=True)
        if args.stage == 'cpu' and plan.get('containment_probe'):
            proof = containment_audit(pool)
            (pool/'containment_audit_v1.json').write_text(json.dumps(proof,indent=2)+'\n')
            assert proof['decision'] == 'PASS native containment', proof


if __name__ == '__main__':
    import sys
    from sensenova_readonly_dispatch_controller_v2 import run
    run(sys.modules[__name__], 'pi')
