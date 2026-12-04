"""Run original336 primary after candidate64 prerequisites; exact restore."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import signal
import subprocess
import sys
import time
import urllib.request

ROOT = Path('/Users/peter/projects/fastmd')
bootstrap = Path('/private/tmp/incise-section64-primary-bootstrap-v1.json')
campaign = json.loads(bootstrap.read_text())
registered_bootstrap = dict(campaign)
out = ROOT / 'bench/results/sensenova_section_reports64_primary_transition_v1_20261203'
assert not out.exists()
out.mkdir()
(out / 'controller.py.txt').write_bytes(Path(__file__).read_bytes())
(out / 'bootstrap.json').write_bytes(bootstrap.read_bytes())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
plist = Path(campaign['launch_agent'])
original = plistlib.loads(plist.read_bytes())
service_label = f"gui/{os.getuid()}/" + original['Label']
deadline = campaign['deadline_unix']
child = active = None
stopped = False
state = {'scope': 'Candidate64 all original336 actual primary turns; all6 full56 quality/latency and separate release gates required. Original336/full56 actual gates remain open.', 'actual': []}


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8081' + path, timeout=5) as response:
        return json.load(response)


def ready(build):
    end = min(time.time() + 180, deadline)
    while time.time() < end:
        if child is not None and child.poll() is not None:
            raise RuntimeError('Temporary server exited')
        try:
            props = get('/props')
            if props['build_info'] == build and all(not s['is_processing'] for s in get('/slots')):
                return props
        except OSError:
            pass
        time.sleep(.25)
    raise RuntimeError('Server readiness deadline')


def stop_group(proc):
    if proc is not None and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=10)


def interrupted(signum, frame):
    raise SystemExit('Interrupted; restore original service')


signal.signal(signal.SIGTERM, interrupted)
try:
    registration_path = ROOT / 'bench/sensenova_section_reports64_primary_v1_20261203_addendum.json'
    registration = json.loads(registration_path.read_text())
    assert registration['helpers'][str(Path(__file__))] == sha(__file__)
    bootstrap_helper = '/private/tmp/incise-section64-primary-bootstrap-v2.py'
    assert registration['helpers'][bootstrap_helper] == sha(bootstrap_helper)
    spec = importlib.util.spec_from_file_location('primary64_bootstrap', bootstrap_helper)
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    base, close_path, *_ = setup.prerequisites()
    assert str(close_path) == campaign['broader_closeout'] and sha(close_path) == campaign['broader_closeout_sha256']
    for key in ['native_closeout','focus_closeout','candidate_manifest','fallback_audit','section_audit','package_restoration']:
        assert campaign[key] == base[key] and campaign[key+'_sha256'] == base[key+'_sha256'] and sha(campaign[key]) == campaign[key+'_sha256']
    assert sha(campaign['node']) == campaign['node_sha256']
    manifest = json.loads(Path(campaign['candidate_manifest']).read_text())
    (out / 'native-closeout.json').write_bytes(Path(campaign['native_closeout']).read_bytes())
    checkpoint = json.loads(Path(campaign['checkpoint_record']).read_text())
    assert sha(campaign['checkpoint_record']) == campaign['checkpoint_record_sha256']
    (out / 'checkpoint.json').write_bytes(Path(campaign['checkpoint_record']).read_bytes())
    st = Path(checkpoint['path']).stat()
    assert (st.st_size, st.st_mtime_ns, st.st_ino) == (checkpoint['bytes'], checkpoint['mtime_ns'], checkpoint['inode'])
    assert checkpoint['sha256'] == '8fde4d37bba2b664000e652044efb437d4decd43d996ffc3aec29fd580a2cd88'
    assert sha(plist) == campaign['launch_agent_sha256']
    assert sha(campaign['server_binary']) == campaign['server_binary_sha256']
    for name, digest in campaign['server_artifacts'].items():
        assert sha(Path(campaign['server_binary']).parent / name) == digest, name
    before = ready('b12866-c5d9ad576')
    assert before == campaign['original_runtime']
    (out / 'original-before.json').write_text(json.dumps(before, indent=2) + '\n')
    subprocess.run(['launchctl', 'bootout', service_label], check=True)
    stopped = True
    with (out / 'patched-server.log').open('x') as log:
        child = subprocess.Popen([campaign['server_binary'], *original['ProgramArguments'][1:]],
            cwd=original.get('WorkingDirectory'), env={**os.environ, **original.get('EnvironmentVariables', {}),
            'LLAMA_SERVER_SLOTS_DEBUG': '1'}, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        props = ready('b0-unknown')
        expected, observed = dict(campaign['reference_runtime']), dict(props)
        expected.pop('media_marker', None)
        observed.pop('media_marker', None)
        assert expected == observed, 'Temporary runtime metadata drift'
        (out / 'captured-runtime.json').write_text(json.dumps(props, indent=2) + '\n')
        print('Exact temporary runtime captured; awaiting committed original336 primary plans, no inference yet', flush=True)
        marker = Path('/private/tmp/incise-section64-primary-ready-v1.json')
        while not marker.exists():
            assert time.time() < deadline, 'Setup deadline'
            time.sleep(.25)
        launch = json.loads(marker.read_text())
        path = ROOT / 'bench/sensenova_section_reports64_primary_campaign_v1_20261203.json'
        assert sha(path) == launch['campaign_sha256']
        campaign = json.loads(path.read_text())
        assert all(campaign[k] == v for k,v in registered_bootstrap.items())
        assert campaign['bootstrap_sha256'] == sha(bootstrap)
        assert sha(campaign['registration']) == campaign['registration_sha256'] and json.loads(Path(campaign['registration']).read_text()) == registration
        assert campaign['deadline_unix'] == deadline and campaign['runtime'] == props
        assert sha(__file__) == campaign['controller_sha256']
        snapshot=Path(campaign['plans'][0]['snapshot'])
        assert sha(snapshot/'snapshot.json')==campaign['plans'][0]['snapshot_manifest_sha256']
        sys.path.insert(0, str(snapshot / 'bench'))
        assert sha(campaign['promotion_audit'])==campaign['promotion_audit_sha256']
        spec=importlib.util.spec_from_file_location('section64_report',campaign['promotion_audit']);promotion=importlib.util.module_from_spec(spec);spec.loader.exec_module(promotion)
        from sensenova_workflow_audit_v3 import audit
        from sensenova_completed_guard_audit_v2 import audit as completed
        from sensenova_cross_host_gate_v1 import audit as full_gate
        (out / 'campaign.json').write_bytes(path.read_bytes())
        assert campaign['allowed_stages'] == ['live'] and len(campaign['plans']) == 6
        assert [e['seed'] for e in campaign['plans']] == [307,307,331,331,353,353]
        assert sha('/private/tmp/incise-seal-primary56-section64-v2.py')==campaign['sealer_sha256']
        assert sum(e['turns'] for e in campaign['plans'])==campaign['primary_turns']==336
        assert [(e['host'],e['seed']) for e in campaign['plans']]==[(h,s) for s in [307,331,353] for h in ['hermes','pi']]
        assert sha('/private/tmp/incise-section64-primary-equivalence-v1.py') == campaign['equivalence_helper_sha256']
        verifier_path = '/private/tmp/incise-section64-primary-verify-plan-v1.py'
        assert sha(verifier_path) == campaign['plan_verifier_sha256']
        vs = importlib.util.spec_from_file_location('primary64_verify', verifier_path)
        verifier = importlib.util.module_from_spec(vs); vs.loader.exec_module(verifier)
        # Verify every frozen population before the first actual model choice.
        for prepared in campaign['plans']:
            prepared_path = ROOT / prepared['path']
            assert sha(prepared_path) == prepared['sha256']
            verifier.verify(json.loads(prepared_path.read_text()), prepared['host'])
        setup.package_bytes(manifest,setup.execution_packages())
        for entry in campaign['plans']:
            assert time.time() < deadline
            plan_path = ROOT / entry['path']
            assert sha(plan_path) == entry['sha256']
            plan = json.loads(plan_path.read_text())
            assert plan['source_snapshot_root'] == entry['snapshot']
            assert plan['native_equivalence']['decision'] == 'PASS exact candidate64 native-to-primary inputs with typed JSON'
            verifier.verify(plan, entry['host'])
            setup.package_bytes(manifest,setup.execution_packages())
            assert sha(Path(entry['snapshot'])/'snapshot.json')==entry['snapshot_manifest_sha256']
            assert sha(Path(entry['snapshot'])/'bench/sensenova_workflow_audit_v3.py')==plan['source_sha256']['bench/sensenova_workflow_audit_v3.py']
            assert sha(snapshot/'bench/sensenova_workflow_audit_v3.py')==plan['source_sha256']['bench/sensenova_workflow_audit_v3.py']
            assert sha(snapshot/'bench/sensenova_cross_host_gate_v1.py')==plan['source_sha256']['bench/sensenova_cross_host_gate_v1.py']
            native = Path(plan['results']['cpu'])
            assert sha(native / 'raw.jsonl') == plan['native_equivalence']['native_raw_sha256']
            ns=json.loads((native/'summary.json').read_text());assert ns['recorded_turns']==entry['turns'] and ns['actual_provider_requests']==0 and ns['stopped'] is None
            pool = Path(plan['results']['live'])
            assert not pool.exists()
            print('START original full56 actual primary', entry['host'], entry['seed'], flush=True)
            with (out / (entry['label'] + '.log')).open('x') as log:
                active = subprocess.Popen([sys.executable, '/private/tmp/incise-run-frozen-plan.py', 'live', str(plan_path), entry['sha256']], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    rc = active.wait(timeout=max(1, deadline-time.time()))
                except BaseException:
                    stop_group(active)
                    raise
                finally:
                    active = None
            print('AWAIT_ADJUDICATION', entry['seed'], 'collector_exit', rc, flush=True)
            while not (pool / 'adjudication_v1.json').exists():
                assert time.time() < deadline, 'Review deadline'
                time.sleep(.25)
            reviewed = json.loads((pool / 'adjudication_v1.json').read_text())
            assert reviewed['raw_sha256'] == sha(pool / 'raw.jsonl')
            state['actual'].append({'host':entry['host'],'seed':entry['seed'], 'pool':str(pool), 'collector_exit':rc, 'adjudication':reviewed})
            if not reviewed['decision'].startswith('PASS'):
                break
            assert rc == 0 and reviewed['actual_model_requests'] >= entry['turns'] and reviewed['scripted_choices'] == 0
            summary = json.loads((pool / 'summary.json').read_text())
            assert summary['stage'] == 'live' and summary['recorded_turns'] == entry['turns'] and summary['actual_provider_requests'] == reviewed['actual_model_requests'] and summary['stopped'] is None
            assert audit(pool,entry['host'])['errors']==[]
            assert full_gate(pool,entry['host'])['errors']==[]
            if entry['host']=='hermes':
                fallback_path=Path(campaign['fallback_audit']);fs=importlib.util.spec_from_file_location('primary_fallback_v3',fallback_path);fm=importlib.util.module_from_spec(fs);fs.loader.exec_module(fm);fallback=fm.audit(pool,actual=True);assert not fallback['errors'] and fallback['context_frames']>=2,fallback
                report=promotion.audit(pool,actual=True);assert report['decision']=='PASS actual verified promotion report' and report['eligible_writes']==1,report
                section_path = Path(campaign['section_audit']); assert sha(section_path)==campaign['section_audit_sha256']
                ss=importlib.util.spec_from_file_location('primary64_sections',section_path); sm=importlib.util.module_from_spec(ss); ss.loader.exec_module(sm)
                sections=sm.audit(pool,actual=True); assert sections['decision']=='PASS actual section report audit v2' and not sections['errors'] and sections['eligible_writes']==15,sections
            print('PASS original full56 actual primary', entry['seed'], flush=True)
        state['decision'] = 'PASS candidate64 original336 actual primary qualification; separate final release gates remain open' if len(state['actual']) == 6 and all(e['adjudication']['decision'].startswith('PASS') for e in state['actual']) else 'FAIL candidate64 original336 primary qualification; preserve failure and unattempted controls'
except BaseException as exc:
    state['decision'] = 'FAIL or INCOMPLETE candidate64 original336 primary qualification; retain all attempts'
    state['error'] = repr(exc)
    raise
finally:
    stop_group(active)
    if child is not None:
        stop_group(child)
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=30)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=10)
        state['temporary_server_exit_code'] = child.returncode
        child = None
    if stopped:
        proc = subprocess.run(['launchctl', 'bootstrap', f'gui/{os.getuid()}', str(plist)], capture_output=True, text=True)
        state['bootstrap_returncode'] = proc.returncode
        end = time.time() + 180
        while time.time() < end:
            try:
                restored = get('/props')
                if restored['build_info'] == 'b12866-c5d9ad576' and all(not s['is_processing'] for s in get('/slots')):
                    expected, observed = dict(before), dict(restored)
                    expected.pop('media_marker', None)
                    observed.pop('media_marker', None)
                    assert expected == observed, 'Original runtime drift'
                    state['restored'] = True
                    (out / 'original-restored.json').write_text(json.dumps(restored, indent=2) + '\n')
                    break
            except OSError:
                pass
            time.sleep(.25)
        assert state.get('restored'), 'Restoration unverified'
        assert state['bootstrap_returncode'] == 0, 'Original service bootstrap failed'
        state['launch_agent_unchanged'] = sha(plist) == campaign['launch_agent_sha256']
        assert state['launch_agent_unchanged']
        print('Original service restored and idle', flush=True)
    state['observed_unix'] = time.time()
    (out / 'result.json').write_text(json.dumps(state, indent=2) + '\n')
print(state.get('decision', 'INCOMPLETE native control; inspect retained evidence'), flush=True)
