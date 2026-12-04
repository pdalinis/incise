"""Read-only check of the recorded SenseNova/Hermes configuration recipe.

Explicit human diagnostic; never registered in ordinary model tool menus.
"""
import argparse
from importlib import import_module
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

MODEL = 'sensenova-loop-9b-q8'
SAMPLING = {'temperature': 1.0, 'top_p': 0.95, 'top_k': 0, 'min_p': 0.0,
            'repeat_penalty': 1.0, 'presence_penalty': 0.0}


def mapping(value):
    return value if isinstance(value, dict) else {}


def add(findings, code, field, message, severity='error'):
    findings.append({'code': code, 'severity': severity, 'field': field, 'message': message})


def inspect_cap_configuration(environment):
    return inspect_relay_configuration(environment, 'INCISE_HERMES_VERIFIED_CAP_REPORT', 'cap',
                                       'cap report', 'cap')


def inspect_strict_configuration(environment):
    return inspect_relay_configuration(environment, 'INCISE_HERMES_TOOL_ONLY', 'strict',
                                       'strict prepared calls', 'strict prepared-call')


def inspect_relay_configuration(environment, flag_name, prefix, label, recipe):
    findings = []
    flag = environment.get(flag_name)
    if flag not in (None, '', '0', '1'):
        add(findings, prefix + '.optin', flag_name,
            f'Use 1 to enable the optional {label}, or unset/0 to leave it disabled.')
    if flag != '1':
        return findings
    selected = environment.get('HERMES_NEMO_RELAY_PLUGINS_TOML')
    if not isinstance(selected, str) or not selected:
        add(findings, prefix + '.configuration', 'HERMES_NEMO_RELAY_PLUGINS_TOML',
            f'Select a readable local Relay TOML file for the {recipe} option; the recorded recipe uses a new empty file.')
        return findings
    try:
        path = Path(selected).expanduser()
        if not path.is_file():
            raise ValueError
        with path.open('rb') as stream:
            data = stream.read(65537)
        if len(data) > 65536:
            raise ValueError
        if data.strip():
            import tomllib
            config = tomllib.loads(data.decode('utf-8'))
            if config:
                add(findings, prefix + '.configuration_recipe', 'HERMES_NEMO_RELAY_PLUGINS_TOML',
                    f'The recorded {recipe} recipe selects an empty Relay configuration. Other plugin configurations require their own dispatch evidence.', 'warning')
    except (OSError, ValueError, UnicodeError, ImportError):
        add(findings, prefix + '.configuration', 'HERMES_NEMO_RELAY_PLUGINS_TOML',
            'Select a readable valid Relay TOML file no larger than 64 KiB; use the installed Hermes Python to parse nonempty TOML. No file contents are printed.')
    return findings


def inspect_recipe(config, environment, *, model=None, provider=None, profile=None):
    findings = inspect_cap_configuration(environment) + inspect_strict_configuration(environment)
    if not isinstance(config, dict):
        add(findings, 'config.shape', 'config', 'Configuration must be a mapping.')
        return findings, None
    enabled = mapping(config.get('plugins')).get('enabled')
    if not isinstance(enabled, list) or 'incise' not in enabled:
        add(findings, 'plugin.enabled', 'plugins.enabled', 'Enable incise in the selected configuration, then verify actual registration with Hermes Plugin Doctor.')
    model_config = mapping(config.get('model'))
    selected = model or model_config.get('default') or (config.get('model') if isinstance(config.get('model'), str) else None)
    alias = provider or model_config.get('provider')
    if selected != MODEL:
        add(findings, 'model.identity', 'model.default', f'Select the exact {MODEL} identity; other aliases are not the measured profile.')
    selected_profile=profile or environment.get('INCISE_PROFILE','auto')
    if selected_profile not in {'auto','safe-routed'}:
        add(findings, 'profile.explicit', 'INCISE_PROFILE', 'Use auto or explicit safe-routed for this SenseNova workflow.', 'warning')
    if selected_profile=='auto' and environment.get('INCISE_MODEL_FAMILY','').lower() not in {'','sensenova'}:
        add(findings,'profile.override','INCISE_MODEL_FAMILY','This explicit family override disables the SenseNova workflow. Remove it or select sensenova to reproduce this recipe.','warning')
    if mapping(mapping(config.get('tools')).get('tool_search')).get('enabled')!='off':
        add(findings,'tools.eager','tools.tool_search.enabled','Use off for the recorded ordinary-file/terminal tool composition. Other discovery settings need their own evidence.','warning')
    agent = mapping(config.get('agent'))
    if agent.get('reasoning_effort') is not None:
        add(findings, 'reasoning.native', 'agent.reasoning_effort', 'Set native reasoning_effort to null, and do not pass --reasoning none or medium for this server.')
    elif 'reasoning_effort' not in agent:
        add(findings, 'reasoning.implicit', 'agent.reasoning_effort', 'Set reasoning_effort explicitly to null when reproducing the recorded recipe.', 'warning')
    override = mapping(mapping(mapping(config.get('model_overrides')).get('custom')).get(MODEL))
    if override.get('supports_reasoning') is not False:
        add(findings, 'provider.capability_key', f'model_overrides.custom.{MODEL}.supports_reasoning', 'Set supports_reasoning to false under custom, not the provider alias; the recorded host normalizes custom providers to custom.')
    if override.get('supports_tools') is not True:
        add(findings, 'provider.tools', f'model_overrides.custom.{MODEL}.supports_tools', 'Set supports_tools to true for the exact model override.')
    providers = mapping(config.get('providers'))
    provider_config = mapping(providers.get(alias)) if isinstance(alias, str) else {}
    if not provider_config:
        add(findings, 'provider.missing', 'providers', 'Select a configured provider alias using model.provider or --provider.')
    if provider_config.get('transport') != 'chat_completions':
        add(findings, 'provider.transport', 'providers.<alias>.transport', 'Use chat_completions for the recorded local server recipe.')
    extra = mapping(provider_config.get('extra_body'))
    if extra.get('max_tokens')!=4096:
        add(findings,'output.provider','providers.<alias>.extra_body.max_tokens','Set 4096 in provider extra_body so native iteration summaries retain the output cap.','warning')
    if extra.get('parallel_tool_calls') is not False:
        add(findings,'parallel.provider','providers.<alias>.extra_body.parallel_tool_calls','Set false in provider extra_body so native iteration summaries retain this control.','warning')
    if 'INCISE_HERMES_SEED' in environment:
        try:
            seed=int(environment['INCISE_HERMES_SEED'])
            if not 0<=seed<=2**32-1:raise ValueError
            if type(extra.get('seed')) is not int or extra.get('seed')!=seed:
                add(findings,'seed.provider','providers.<alias>.extra_body.seed','For seeded reproduction, use the same seed in provider extra_body and INCISE_HERMES_SEED; native summaries bypass plugin request controls.','warning')
        except (ValueError,TypeError):
            add(findings,'seed.invalid','INCISE_HERMES_SEED','Use an integer seed from 0 through 4294967295.')
    if mapping(extra.get('chat_template_kwargs')).get('enable_thinking') is not False:
        add(findings, 'thinking.template', 'providers.<alias>.extra_body.chat_template_kwargs.enable_thinking', 'Send enable_thinking=false explicitly; this is separate from native reasoning-effort control.')
    for key, expected in SAMPLING.items():
        value = extra.get(key)
        if key in extra and (isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value))):
            add(findings, 'sampling.invalid', f'providers.<alias>.extra_body.{key}', 'Use a finite numeric sampler value; booleans are not numbers in provider JSON.')
        elif value != expected:
            add(findings, 'sampling.recipe', f'providers.<alias>.extra_body.{key}', f'The measured recipe uses {key}={expected}. Other settings require their own evidence.', 'warning')
    for field, value in [('agent.context_length', agent.get('context_length')), ('model_overrides.custom.<model>.context_window', override.get('context_window'))]:
        if value != 131072:
            add(findings, 'context.recipe', field, 'The measured composition uses a 131072-token context; this check does not qualify other context sizes.', 'warning')
    raw_cap = environment.get('INCISE_HERMES_MAX_TOKENS')
    if raw_cap is None:
        add(findings, 'output.implicit', 'INCISE_HERMES_MAX_TOKENS', 'Set 4096 explicitly to reproduce the measured output cap.', 'warning')
    else:
        try:
            cap = int(raw_cap)
            if cap <= 0:
                raise ValueError
            if cap != 4096:
                add(findings, 'output.recipe', 'INCISE_HERMES_MAX_TOKENS', 'The measured output cap is 4096.', 'warning')
        except (ValueError, TypeError):
            add(findings, 'output.invalid', 'INCISE_HERMES_MAX_TOKENS', 'Use a positive integer output cap.')
    parallel = environment.get('INCISE_HERMES_PARALLEL_TOOL_CALLS')
    if parallel is not None:
        if parallel.lower() not in ('true', 'false'):
            add(findings, 'parallel.invalid', 'INCISE_HERMES_PARALLEL_TOOL_CALLS', 'Use true or false, matching the plugin parser.')
        elif parallel.lower() == 'true':
            add(findings, 'parallel.recipe', 'INCISE_HERMES_PARALLEL_TOOL_CALLS', 'The measured recipe disables parallel tool calls.', 'warning')
    url = model_config.get('base_url') or provider_config.get('base_url')
    if model_config.get('base_url') and provider_config.get('base_url') and str(model_config['base_url']).rstrip('/') != str(provider_config['base_url']).rstrip('/'):
        add(findings, 'endpoint.conflict', 'model.base_url/providers.<alias>.base_url', 'Keep the model and provider endpoints consistent in this recipe.')
    try:
        parts = urllib.parse.urlsplit(url if isinstance(url, str) else '')
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError
        parts.port  # Validate an explicitly supplied TCP port without connecting.
    except ValueError:
        add(findings, 'endpoint.invalid', 'base_url', 'Use an HTTP(S) API base URL without embedded credentials, query or fragment. Keep credentials in api_key.')
        url = None
    # Return connection data separately. It must never be serialized in reports.
    secret = model_config.get('api_key') or provider_config.get('api_key')
    return findings, {'base_url': url, 'api_key': secret, 'declared_context': agent.get('context_length')}


def inspect_binary(binary, expected_version):
    findings = []
    path = Path(binary).expanduser() if binary else None
    if path is None or not path.is_file() or not os.access(path, os.X_OK):
        add(findings, 'binary.missing', 'INCISE_BIN', 'Install the CLI matching this plugin, or set INCISE_BIN to its executable path. A zero-exit Plugin Doctor with zero registrations is not a working install.')
        return findings
    try:
        result = subprocess.run([str(path), '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode or result.stdout.strip() != f'incise {expected_version}':
            add(findings, 'binary.version', 'INCISE_BIN', 'Use the CLI and Hermes plugin from the same release.')
            return findings
        result = subprocess.run([str(path), 'schema'], capture_output=True, text=True, timeout=5)
        schemas = json.loads(result.stdout)
        if result.returncode or not isinstance(schemas, list) or {s.get('name') for s in schemas if isinstance(s, dict)} != {'table_edit', 'list_edit', 'section_edit', 'frontmatter_edit', 'table_get'}:
            raise ValueError
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
        add(findings, 'binary.unusable', 'INCISE_BIN', 'The selected executable did not return the expected read-only Incise version/schema reports.')
    return findings


def inspect_host(environment=None):
    findings=[]
    environment = os.environ if environment is None else environment
    cap = environment.get('INCISE_HERMES_VERIFIED_CAP_REPORT') == '1'
    strict = environment.get('INCISE_HERMES_TOOL_ONLY') == '1'
    prefix = 'cap' if cap else 'strict'
    try:
        kinds=import_module('hermes_cli.middleware').VALID_MIDDLEWARE
        if not {'llm_request','tool_execution'}<=set(kinds):
            add(findings,'host.middleware','hermes_cli.middleware','Use a Hermes build supporting both llm_request and tool_execution middleware. This check does not prove live dispatch.')
        if (cap or strict) and 'llm_execution' not in kinds:
            add(findings, prefix + '.middleware', 'hermes_cli.middleware',
                'The optional Relay controls require public llm_execution middleware in the installed Hermes build.')
    except Exception:
        add(findings,'host.unavailable','hermes_cli.middleware','Run with the installed Hermes Python and a build supporting request and tool-execution middleware. No host exception details are printed.')
    if cap or strict:
        try:
            relay = import_module('nemo_relay')
            required = [relay.scope.get_handle, relay.intercepts.register_llm_request,
                        relay.intercepts.deregister_llm_request, relay.LLMRequest,
                        relay.AnnotatedLLMRequest, relay.LLMRequestInterceptOutcome]
            if not all(callable(value) for value in required):
                raise ValueError
            # Pure public data/codec construction: no pipeline initialization,
            # callbacks, scopes, provider execution or network traffic.
            request = relay.LLMRequest({}, {'model': MODEL, 'messages': []})
            view = relay.AnnotatedLLMRequest([], instructions=None, model=MODEL,
                params=None, tools=None, tool_choice='none', api_specific=None,
                extra={'extra_body': {'grammar': 'root ::= "setup-only"\n', 'grammar_lazy': False}})
            codec = relay.codecs.OpenAIChatCodec()
            codec.decode(request)
            encoded = codec.encode(view, request)
            relay.LLMRequestInterceptOutcome(request, view)
            if (encoded.content.get('tool_choice') != 'none'
                    or encoded.content.get('extra_body', {}).get('grammar_lazy') is not False
                    or encoded.content.get('extra_body', {}).get('grammar') != 'root ::= "setup-only"\n'):
                raise ValueError
        except Exception:
            add(findings, prefix + '.relay_api', 'nemo_relay',
                'Use the installed Hermes Python with the public NeMo Relay request-intercept, scope and annotated Chat Completions codec APIs. The tested package is NeMo Relay 0.8.4. No host exception details are printed.')
    return findings


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def inspect_endpoint(connection):
    findings = []
    if not connection or not connection.get('base_url'):
        return findings
    headers = {'Accept': 'application/json'}
    key = connection.get('api_key')
    if isinstance(key, str) and key:
        headers['Authorization'] = 'Bearer ' + key
    try:
        request = urllib.request.Request(connection['base_url'].rstrip('/') + '/models', headers=headers)
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=8) as response:
            value = json.load(response)
        names = {m.get('id') for m in value.get('data', []) if isinstance(m, dict)}
        if MODEL not in names:
            add(findings, 'endpoint.model', 'base_url', 'The models endpoint does not advertise the exact SenseNova model ID.')
    except urllib.error.HTTPError as error:
        add(findings, 'endpoint.http', 'base_url', f'The models endpoint returned HTTP {error.code}. Check the configured URL and credentials.')
        error.close()
    except (OSError, ValueError, TypeError, AttributeError):
        add(findings, 'endpoint.unavailable', 'base_url', 'The models endpoint is unavailable or did not return an OpenAI-compatible model list.')
    return findings


def load_config(path):
    text = Path(path).expanduser().read_text()
    try:
        return json.loads(text)
    except ValueError:
        try:
            import yaml
        except ImportError:
            raise ValueError('Use JSON configuration or run with the installed Hermes Python for YAML support.') from None
        try:
            return yaml.safe_load(text)
        except yaml.YAMLError:
            raise ValueError('Configuration is not valid JSON/YAML; no input values are printed.') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only check of the recorded SenseNova/Hermes recipe, without inference or configuration changes.')
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--binary', help='Defaults to INCISE_BIN or incise on PATH')
    parser.add_argument('--model')
    parser.add_argument('--provider')
    parser.add_argument('--profile')
    parser.add_argument('--check-endpoint', action='store_true', help='Read /models; never send a generation request')
    parser.add_argument('--check-host', action='store_true', help='Read installed Hermes middleware capabilities; never start an agent')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    findings, connection = [], None
    try:
        config = load_config(args.config)
        findings, connection = inspect_recipe(config, os.environ, model=args.model, provider=args.provider, profile=args.profile)
    except (OSError, ValueError, UnicodeError) as error:
        # Do not include parser exceptions or file contents that may contain keys.
        add(findings, 'config.unreadable', 'config', 'Read a valid JSON/YAML configuration file; use the installed Hermes Python for YAML support.')
    manifest = Path(__file__).with_name('plugin.yaml')
    try:
        version = re.search(r'^version:\s*(\S+)\s*$', manifest.read_text(), re.M).group(1)
    except (OSError, AttributeError):
        version = None
        add(findings, 'plugin.manifest', 'plugin.yaml', 'Run the diagnostic from the matching plugin directory with its manifest.')
    if version:
        findings += inspect_binary(args.binary or os.environ.get('INCISE_BIN') or shutil.which('incise'), version)
    if args.check_endpoint and connection and connection.get('base_url'):
        findings += inspect_endpoint(connection)
    if args.check_host:
        findings += inspect_host(os.environ)
    errors = sum(f['severity']=='error' for f in findings)
    warnings = sum(f['severity']=='warning' for f in findings)
    report = {'schema_version': 1, 'status': 'needs_attention' if errors else ('ready_with_warnings' if warnings else 'ready'),
              'model': MODEL, 'plugin_version': version, 'errors': errors, 'warnings': warnings,
              'endpoint_checked': bool(args.check_endpoint and connection and connection.get('base_url')),
              'host_capabilities_checked': args.check_host,
              'generation_requests': 0, 'configuration_changed': False, 'plugin_registration_checked': False,
              'toolset_activation_checked': False, 'findings': findings,
              'scope': 'Checks the selected config file, supplied model/provider/profile, relevant INCISE environment and CLI. Does not verify live plugin registration, CLI toolset activation, other CLI overrides or broader interactive contexts. Warnings identify differences from the measured recipe, not generally invalid configurations.'}
    if os.environ.get('INCISE_HERMES_VERIFIED_CAP_REPORT') == '1':
        report.update(cap_configuration_checked=True,
                      cap_host_prerequisites_checked=args.check_host,
                      cap_runtime_dispatch_checked=False)
        report['scope'] += ' Optional cap checks validate prerequisites only; they do not execute a native capped request or qualify generated answers.'
    if os.environ.get('INCISE_HERMES_TOOL_ONLY') == '1':
        report.update(strict_configuration_checked=True,
                      strict_host_prerequisites_checked=args.check_host,
                      strict_runtime_dispatch_checked=False)
        report['scope'] += ' Strict prepared-call checks validate prerequisites only; they do not negotiate parser capability, execute a native prepared call or qualify generated answers.'
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f'SenseNova setup: {report["status"]} ({errors} errors, {warnings} warnings)')
        for f in findings:
            print(f'{f["severity"]}: {f["field"]}: {f["message"]}')
        print('No generation requests or configuration changes. ' + report['scope'])
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
