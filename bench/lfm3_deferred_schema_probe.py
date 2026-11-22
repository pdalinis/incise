"""Public CPU-only native-template check. Never calls a generation endpoint."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import urllib.request

from lfm3_deferred_schema import DeferredSchemaHistory
import wiki_campaign as shared


def fixture():
    def tool(name, properties, required):
        return {'type': 'function', 'function': {'name': name, 'description': 'Public CPU fixture tool.',
                'parameters': {'type': 'object', 'properties': properties, 'required': required,
                               'additionalProperties': False}}}
    string = {'type': 'string'}
    base = [tool('read', {'path': string}, ['path']),
            tool('md_focus', {'path': string, 'kind': string, 'heading': string}, ['path', 'kind'])]
    check = tool('focus_list_check', {'match': string, 'checked': {'type': 'boolean'}}, ['match', 'checked'])
    messages = [{'role': 'system', 'content': 'Public synthetic CPU template probe. Follow project instructions.'},
                {'role': 'user', 'content': 'Check off notify on-call in the Tasks list of handbook.md.'}]
    def payload(tools):
        return {'messages': copy.deepcopy(messages), 'tools': copy.deepcopy(tools),
                'chat_template_kwargs': {'enable_thinking': True, 'preserve_thinking': True}}
    requests = [payload(base)]
    def step(name, arguments, result):
        identifier = 'cpu-' + name
        messages.extend([
            {'role': 'assistant', 'content': '', 'reasoning_content': '', 'tool_calls': [
                {'id': identifier, 'type': 'function', 'function': {'name': name, 'arguments': arguments}}]},
            {'role': 'tool', 'tool_call_id': identifier, 'content': result}])
    step('read', {'path': 'INDEX.md'}, 'handbook.md contains the Tasks checklist.')
    requests.append(payload(base))
    step('md_focus', {'path': 'handbook.md', 'kind': 'list', 'heading': 'Tasks'},
         'Selected Tasks list. Item: notify on-call, unchecked. Applicable instructions: preserve all other items.')
    requests.append(payload(base + [check]))
    step('focus_list_check', {'match': 'notify on-call', 'checked': True},
         'Set notify on-call checked. Focus consumed; no focused write is active.')
    requests.append(payload(base))
    return requests


def api(endpoint, body=None):
    if endpoint not in ('props', 'apply-template'):
        raise ValueError('CPU probe permits only properties and template rendering')
    request = urllib.request.Request('http://127.0.0.1:8082/' + endpoint,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def run(work):
    work.mkdir(mode=0o700)
    props = api('props')
    shared.new_json(work / 'props.json', props)
    original = fixture()
    transformer = DeferredSchemaHistory()
    transformed = [transformer.append(value) for value in original]
    headers = {}
    prompts = {}
    for arm, requests in (('control', original), ('deferred', transformed)):
        prompts[arm] = []
        for index, request in enumerate(requests, 1):
            shared.new_json(work / f'{arm}-{index}-request.json', request)
            result = api('apply-template', request)
            shared.new_json(work / f'{arm}-{index}-render.json', result)
            prompt = result.get('prompt')
            if not isinstance(prompt, str) or not prompt:
                raise ValueError('Native template did not return a nonempty prompt')
            prompts[arm].append(prompt)
        headers[arm] = [prompt.split('<|im_end|>', 1)[0] for prompt in prompts[arm]]
    if api('props') != props:
        raise ValueError('Native template/runtime properties changed during CPU rendering')
    checks = {
        'initial_native_prompts_equal': prompts['control'][0] == prompts['deferred'][0],
        'control_header_changes_at_activation': headers['control'][1] != headers['control'][2],
        'control_header_changes_at_consumption': headers['control'][2] != headers['control'][3],
        'deferred_native_system_header_constant': len(set(headers['deferred'])) == 1,
        'dynamic_schema_absent_from_deferred_header': all('focus_list_check' not in h for h in headers['deferred']),
        'dynamic_definition_present_in_tool_response': (
            '<additional_tools>\n{"name": "focus_list_check"' in prompts['deferred'][2]),
        'past_dynamic_definition_retained_after_consumption': (
            '<additional_tools>\n{"name": "focus_list_check"' in prompts['deferred'][3]),
        'consumed_availability_cleared_in_new_tool_response': '<additional_tools>\n\n</additional_tools>' in prompts['deferred'][3],
        'original_fixture_unchanged': original == fixture(),
    }
    import lfm3_deferred_schema
    summary = {'schema_version': 1, 'study': 'lfm3-deferred-schema-native-template-cpu-v1',
               'cpu_only': True, 'generation_requests': 0, 'native_render_requests': 8,
               'checks': checks, 'all_checks_passed': all(checks.values()),
               'server_props_sha256': shared.sha(work / 'props.json'),
               'source_sha256': shared.sha(Path(lfm3_deferred_schema.__file__)),
               'probe_sha256': shared.sha(Path(__file__)),
               'scope': 'Public synthetic native rendering only; no latency, model choice, runtime dispatch, safety or release qualification.',
               'unsupported': ['initial-tool removal/change', 'source-history rewriting or compaction',
                               'non-text tool responses at schema transitions', 'Pi lifecycle/allowlists/standard escape']}
    shared.new_json(work / 'summary.json', summary)
    if not summary['all_checks_passed']:
        raise RuntimeError('Native CPU template checks failed; retain artifacts without promotion')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.work.resolve().is_relative_to(Path(__file__).resolve().parent.parent):
        parser.error('Keep runtime captures outside the repository')
    print(json.dumps(run(args.work)))


if __name__ == '__main__': main()
