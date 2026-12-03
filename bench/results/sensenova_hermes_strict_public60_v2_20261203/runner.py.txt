"""Exercise production strict-request code with installed public SDK and host APIs.

Synthetic owned state and provider echo only: no model, file edit or accuracy
claim. Run using the installed Hermes Python, with an isolated HERMES_HOME.
"""
import argparse
import asyncio
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


async def probe():
    import nemo_relay as sdk
    from hermes_cli.middleware import run_llm_execution_middleware
    from hermes_cli.plugins import PluginContext, PluginManifest, get_plugin_manager

    spec = importlib.util.spec_from_file_location('incise_public_strict_probe', ROOT / 'plugins/hermes/__init__.py',
        submodule_search_locations=[str(ROOT / 'plugins/hermes')])
    plugin = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plugin
    spec.loader.exec_module(plugin)
    from importlib import import_module
    module = import_module(spec.name + '.tool_only')
    schema = {'name': 'section_set_level_target', 'parameters': {
        'type': 'object', 'properties': {}, 'additionalProperties': False}}
    state = SimpleNamespace(sense_nova=True, policy=None, completed=False, ordinary_coding=True,
        turn_id='turn', spec=SimpleNamespace(write=True, schema=schema))
    adapter = SimpleNamespace(_lock=threading.RLock(), _states={('session', 'task'): state})
    identity = dict(session_id='session', task_id='task', turn_id='turn', model=module.MODEL,
                    base_url='http://127.0.0.1:8081/v1', api_mode='chat_completions')
    body = {'model': module.MODEL, 'messages': [{'role': 'user', 'content': 'Synthetic ownership fixture; no file exists.'}],
        'tools': [{'type': 'function', 'function': schema},
                  {'type': 'function', 'function': {'name': 'read_file', 'parameters': {'type': 'object'}}},
                  {'type': 'function', 'function': {'name': 'terminal', 'parameters': {'type': 'object'}}}],
        'extra_body': {'parallel_tool_calls': False, 'max_tokens': 4096, 'temperature': 1.0,
                       'chat_template_kwargs': {'enable_thinking': False}}}
    await sdk.plugin.initialize({})
    checks, seen, verifications = [], [], []
    verifier = SimpleNamespace(verify=lambda *args: verifications.append(args))
    relay = module.PreparedCallRelay(adapter, verifier)
    relay.begin(**identity)
    manager = get_plugin_manager()
    manager.discover_and_load()
    manifest = PluginManifest(name='incise-public-strict-probe', version='0.0.0')
    context = PluginContext(manifest, manager)
    registration = context.register_middleware('llm_execution', relay.llm_execution)

    async def echo(request):
        seen.append(copy.deepcopy(request.content))
        return {'synthetic_provider_echo': True}

    async def execute(request):
        with sdk.scope.scope('synthetic-owner', sdk.ScopeType.Function) as parent:
            with sdk.scope.scope('hermes.logical_llm_call', sdk.ScopeType.Function, handle=parent,
                    metadata={'hermes.relay.schema_version': module.SCHEMA,
                              'hermes.relay.runtime_instance': 'strict-public-probe', 'hermes.call_role': 'primary'}):
                return await sdk.llm.execute('openai.chat_completions', sdk.LLMRequest({}, request),
                                             echo, codec=sdk.codecs.OpenAIChatCodec())

    # The real Hermes middleware chain is synchronous; its terminal awaits the
    # public SDK in a separate loop. Scopes are created in that terminal.
    def terminal(request):
        return asyncio.run(execute(request))

    def host_call():
        return run_llm_execution_middleware(copy.deepcopy(body), terminal, **identity)

    try:
        await asyncio.to_thread(host_call)
        assert len(seen) == 1 and len(verifications) == 1, (seen, verifications)
        expected = copy.deepcopy(body)
        expected['tool_choice'] = {'type': 'function', 'function': {'name': schema['name']}}
        expected['extra_body']['chat_template_kwargs']['incise_tool_only'] = True
        received = copy.deepcopy(seen[0])
        headers = received.pop('extra_headers')
        assert len(headers) == 1 and module.HEADER in headers
        assert received == expected, (received, expected)
        checks.append('Actual host public llm_execution chain and SDK constrain named choice/strict flag only; provider echo once.')
        relay.end(session_id='session')
        relay.begin(**identity)
        before = len(seen)
        def reject(*args):
            raise module.StrictPreparedError('synthetic unsupported runtime before provider')
        verifier.verify = reject
        caught = None
        try:
            await asyncio.to_thread(host_call)
        except Exception as error:
            caught = {'type': type(error).__name__, 'message': str(error)}
        assert caught is not None and 'synthetic unsupported runtime' in caught['message'], caught
        assert len(seen) == before, seen
        checks.append('Production interceptor runtime rejection propagates through real public Hermes execution chain with zero additional provider echoes.')
        relay.close()
        await asyncio.to_thread(host_call)
        assert len(seen) == before + 1 and seen[-1] == body, seen
        checks.append('Unloaded production relay leaves ordinary request exactly unchanged and provider echo executes once.')
        return {'decision': 'PASS production strict public host/SDK boundary', 'checks': checks,
                'caught_exception': caught, 'supported_echo_calls': 1, 'rejected_echo_calls': 0,
                'normal_after_cleanup_echo_calls': 1, 'network_requests': 0, 'model_requests': 0,
                'scope': 'Synthetic owned adapter state, verifier and provider echo; actual installed public Hermes middleware and NeMo SDK. Not full native agent dispatch, runtime capability negotiation, mutation, generation or accuracy qualification.'}
    finally:
        relay.close()
        registration.dispose()
        await sdk.plugin.clear_async()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert os.environ.get('INCISE_HERMES_TOOL_ONLY') == '1'
    assert os.environ.get('HERMES_NEMO_RELAY_PLUGINS_TOML')
    assert os.environ.get('HERMES_HOME', '').startswith('/private/tmp/'), 'Use an isolated temporary Hermes home.'
    args.output.mkdir(parents=True, exist_ok=False)
    result = None
    try:
        result = asyncio.run(probe())
        code = 0
    except Exception as error:
        result = {'decision': 'FAIL production strict public boundary', 'error': repr(error), 'model_requests': 0}
        code = 1
    result['source_sha256'] = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [Path(__file__).resolve(), ROOT/'plugins/hermes/tool_only.py', ROOT/'plugins/hermes/__init__.py']}
    (args.output/'result.json').write_text(json.dumps(result, indent=2) + '\n')
    (args.output/'runner.py.txt').write_bytes(Path(__file__).read_bytes())
    print(json.dumps(result))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
