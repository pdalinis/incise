#!/usr/bin/env python3
"""Exercise packaged provider examples, real host config loaders and dummy-key auth."""
import argparse, importlib.util, json, shutil, subprocess, tarfile, tempfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(artifacts, evidence):
    evidence.mkdir()
    stage = Path(tempfile.mkdtemp(prefix='incise-minicpm5-moe-config-')).resolve()
    (stage/'plugins').mkdir(); (stage/'bench/results').mkdir(parents=True)
    with tarfile.open(artifacts/'pi-incise-0.10.0-rc.1.tgz') as archive:
        archive.extractall(stage, filter='data')
    (stage/'package').rename(stage/'plugins/pi')
    with tarfile.open(artifacts/'incise-hermes-v0.10.0-rc.1.tar.gz') as archive:
        archive.extractall(stage/'plugins', filter='data')
    (stage/'plugins/incise').rename(stage/'plugins/hermes')
    (stage/'plugins/pi/node_modules').symlink_to((ROOT/'plugins/pi/node_modules').resolve())
    for kind in ['debug', 'release']:
        (stage/'target'/kind).mkdir(parents=True); (stage/'target'/kind/'incise').symlink_to(ROOT/'target/release/incise')
    shutil.copy2(ROOT/'bench/mellum_checking_cli_v2.py', stage/'bench/mellum_checking_cli_v2.py')
    worker = (ROOT/'bench/minicpm5_moe_pi_trial_v1.mjs').read_text()
    start = worker.index('\tconst requestedModel = modelFor(request);')
    end = worker.index('\n\tconst settingsManager = ', start)
    worker = worker[:start]+'''\tawait modelRuntime.refresh({ allowNetwork: false });
    const model = modelRuntime.getModel("modelbest", request.model.id);
    if (!model) throw new Error("Packaged ModelBest model configuration did not load");
    const requestedModel = model;
'''+worker[end:]
    (stage/'bench/minicpm5_moe_pi_trial_v1.mjs').write_text(worker)
    (evidence/'config-pi-worker.mjs').write_text(worker)
    spec = importlib.util.spec_from_file_location('config_host', ROOT/'bench/minicpm5_moe_rc_full_v1.py')
    host = importlib.util.module_from_spec(spec); spec.loader.exec_module(host)
    all_tasks = host.tasks(); selected = {name: all_tasks[name] for name in ['set-build-target', 'update-cell-multi-table']}
    for task in selected.values():
        fixture = stage/task['fixture']; fixture.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/task['fixture'], fixture)
    host.ROOT = stage; host.tasks = lambda: selected
    auth = []
    def server_factory(address, handler):
        original = handler.do_POST
        def observed(self):
            if self.path.rstrip('/').endswith('/chat/completions'):
                auth.append({'expected_dummy_key': self.headers.get('Authorization') == 'Bearer rc-config-test-key'})
            return original(self)
        handler.do_POST = observed
        return ThreadingHTTPServer(address, handler)
    host.ThreadingHTTPServer = server_factory
    original_run = subprocess.run
    def configured_run(*args, **kwargs):
        command, env = list(args[0]), kwargs.get('env')
        if env and env.get('HERMES_HOME') and command[0] == '/usr/bin/sandbox-exec':
            env = dict(env); env['MODELBEST_API_KEY'] = 'rc-config-test-key'
            for key in ['INCISE_HERMES_MAX_TOKENS', 'INCISE_HERMES_PARALLEL_TOOL_CALLS', 'INCISE_HERMES_SEED']:
                env.pop(key, None)
            home = Path(env['HERMES_HOME'])
            if '--provider' in command:
                original_config = json.loads((home/'config.yaml').read_text())
                config = json.loads((stage/'plugins/hermes/examples/minicpm5-moe-models.json').read_text())
                base = original_config['model']['base_url']
                config['model']['base_url'] = config['providers']['modelbest']['base_url'] = base
                for key in ['auxiliary', 'auth', 'terminal']:
                    config[key] = original_config[key]
                config['plugins']['auto_update_check_hours'] = 0
                (home/'config.yaml').write_text(json.dumps(config))
                command[command.index('--provider')+1] = 'modelbest'
            else:
                request = json.loads(kwargs['input'])
                config = json.loads((stage/'plugins/pi/examples/minicpm5-moe-models.json').read_text())
                config['providers']['modelbest']['baseUrl'] = request['endpoint']
                (home/'models.json').write_text(json.dumps(config))
            kwargs['env'] = env
        return original_run(command, *args[1:], **kwargs)
    host.subprocess.run = configured_run
    plan = stage/'bench/minicpm5_moe_config_plan.json'; host.prepare(plan); host.run(plan, 'cpu', 'both')
    pool = stage/'bench/results/minicpm5_moe_config_cpu_both'; shutil.copytree(pool, evidence/'actual_hosts')
    rows = [json.loads(line) for line in (pool/'raw.jsonl').read_text().splitlines()]
    assert len(rows) == 4 and all(row['exact_document'] and row['wire_ok'] and not row['source_pin_findings'] for row in rows)
    assert auth and all(item['expected_dummy_key'] for item in auth)
    summary = {'scope': 'CPU only. Actual packaged Pi models.json and Hermes config.yaml loaders, environment-key interpolation and Authorization header. Only endpoint replaced with a local CPU server. No real credential or inference. Hermes benchmark cap/parallel/seed overrides removed to exercise the provider example controls.', 'workflows': len(rows), 'all_exact': True, 'auth_checks': auth, 'artifacts': json.loads((artifacts/'manifest.json').read_text())}
    (evidence/'summary.json').write_text(json.dumps(summary, indent=2)+'\n'); print(json.dumps(summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('artifacts', type=Path); parser.add_argument('evidence', type=Path)
    args = parser.parse_args(); main(args.artifacts, args.evidence)
