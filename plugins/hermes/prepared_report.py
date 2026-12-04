"""Optional native-derived report for fully matched prepared writes.

The input address is deliberately labelled as input: promoting a heading can
move it outside its old parent. No descendant names or final outline are inferred.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re

from .relay_cap import MODEL, compatible_request, local_chat
from . import prepared_scope

TOOL = 'section_set_level_target'
KIND = 'section-set-level-target'


def enabled():
    return os.environ.get('INCISE_HERMES_VERIFIED_REPORT') == '1'


def approval_scope(prompt, policy):
    """Keep an approval-only request verbatim, without resolving an edit target."""
    if (not enabled() or policy is None or policy.kind != 'approval'
            or not policy.reply_only or policy.has_remaining_steps
            or not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2048):
        return None
    from .request_policy import instruction_text
    instructions = instruction_text(prompt)
    if re.search(r'\b(?:also|and|then|afterwards|reply|respond|format|return|'
                 r'explain|summarize|translate|json|yaml|xml|instead)\b', instructions, re.I):
        return None
    # Mask Markdown filename suffixes before checking sentence boundaries.
    sentences = re.sub(r'\.md\b', '   ', instructions, flags=re.I).strip()
    ask = r'ask(?:[ \t]+me)?[ \t]+for[ \t]+(?:approval|confirmation)[ \t]+before[ \t]+'
    direct = re.fullmatch(ask + r'[^.!?;\r\n]+[.!?]?', sentences, re.I)
    # A stated edit followed by an approval instruction is still one pending
    # request. Consume both sentences, without parsing or rewriting the edit.
    desire = re.fullmatch(
        r'I[ \t]+(?:want|would[ \t]+like)[ \t]+to[ \t]+'
        r'(?:add|append|insert|remove|delete|change|modify|rename|replace|update|set|promote)'
        r'[ \t]+[^.!?;\r\n]+\.[ \t]+' + ask
        + r'(?:changing[ \t]+anything|editing(?:[ \t]+anything)?)[.!?]?', sentences, re.I)
    if direct is None and desire is None:
        return None
    return prompt


def approval_constraint(adapter, state, request, session_id, task_id, turn_id,
                        model, base_url, api_mode):
    """Constrain actual generation to a pending-approval receipt, not an edit."""
    if (not enabled() or model != MODEL or not local_chat(base_url, api_mode)
            or not compatible_request(request)
            or not all(isinstance(value, str) and value for value in (session_id, task_id, turn_id))):
        return None
    with adapter._lock:
        if (state is None or adapter._states.get(adapter._key(session_id, task_id)) is not state
                or state.turn_id != turn_id or not state.sense_nova
                or not getattr(state, 'ordinary_coding', False) or state.spec is not None
                or state.completed or state.approval_request is None
                or approval_scope(state.approval_request, state.policy) != state.approval_request):
            return None
        prompt, policy = state.approval_request, state.policy
        # Bind the exact real request rather than a prior turn or policy-only message.
        messages = request.get('messages')
        if not isinstance(messages, list) or not any(isinstance(message, dict) and message.get('role') == 'user'
                   and message.get('content') in (prompt, prompt + '\n\n' + policy.context)
                   for message in messages):
            return None
        report = {'status': 'awaiting_approval', 'user_request': prompt,
                  'mutation_status': 'not_performed',
                  'question': 'May I proceed with the requested edit?'}
        try:
            text = json.dumps(report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return None
        length = len(text.encode('ascii'))
        extra = request.get('extra_body', {})
        budgets = [part[key] for part in (request, extra)
                   for key in ('max_tokens', 'max_completion_tokens') if key in part]
        if length > 2048 or not budgets or any(type(value) is not int or value < length + 1 for value in budgets):
            return None
        return {**request, 'tool_choice': 'none', 'extra_body': {
            **extra, 'grammar': 'root ::= ' + json.dumps(text, ensure_ascii=True) + '\n',
            'grammar_lazy': False}}


def valid_spec(spec):
    if spec is None or not spec.write:
        return False
    expected = (('section-set-level', TOOL) if spec.kind == KIND
                else prepared_scope.OPERATIONS.get(spec.kind))
    if expected is None or (spec.operation, spec.schema.get('name')) != expected:
        return False
    schema = spec.schema.get('parameters')
    return (isinstance(schema, dict) and schema.get('type') == 'object'
            and schema.get('properties') == {} and schema.get('additionalProperties') is False
            and ('required' not in schema or schema['required'] == []))


@dataclass(eq=False)
class Scope:
    spec: object
    path: str
    resolved_input: dict


@dataclass(eq=False)
class Completed:
    scope: Scope
    check: dict
    report: dict


def scope_for_request(normalized_prompt, cwd, spec, model):
    """Consume the entire prompt; never take only its last paragraph."""
    if not enabled() or model != MODEL or not valid_spec(spec):
        return None
    prefix = re.fullmatch(
        r'in[ \t]+(@?(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md))[ \t]*,[ \t]*([\s\S]+)',
        normalized_prompt.strip(), re.I)
    if prefix is None:
        return None
    if spec.kind != KIND:
        try:
            path = str((Path(cwd) / prefix[1].removeprefix('@').strip('`')).resolve())
            arguments = spec.arguments({})
            if (path != str(Path(spec.path).resolve())
                    or not prepared_scope.prepared_request(spec.kind, prefix[2].strip(), arguments)):
                return None
            return Scope(spec, path, copy.deepcopy(arguments))
        except (OSError, ValueError, TypeError, KeyError):
            return None
    match = re.fullmatch(
        r'promote\s+the\s+([^\n]+?)\s+heading\s+under\s+([^\n]+?)\s+to\s+a\s+'
        r'(first|second|third|fourth|fifth|sixth)-level\s+heading,\s*moving\s+its\s+'
        r'subsections\s+with\s+it\.?', prefix[2].strip(), re.I)
    if match is None:
        return None
    try:
        requested = prefix[1].removeprefix('@').strip('`')
        path = str((Path(cwd) / requested).resolve())
        if path != str(Path(spec.path).resolve()):
            return None
        arguments = spec.arguments({})
        levels = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6}
        if (not isinstance(arguments, dict) or set(arguments) != {'section', 'level', 'subtree'}
                or type(arguments['level']) is not int or arguments['level'] != levels[match[3].lower()]
                or arguments['subtree'] is not True or not isinstance(arguments['section'], str)):
            return None
        source = [part.strip() for part in arguments['section'].split('>')]
        requested_source = [part.strip() for part in (match[2] + ' > ' + match[1]).split('>')]
        if len(source) < len(requested_source) or source[-len(requested_source):] != requested_source:
            return None
        return Scope(spec, path, copy.deepcopy(arguments))
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _current(adapter, state, session_id, task_id, turn_id):
    return (state is not None and session_id and task_id and turn_id
            and adapter._states.get(adapter._key(session_id, task_id)) is state
            and state.turn_id == turn_id and state.sense_nova
            and getattr(state, 'ordinary_coding', False) and state.policy is None
            and state.completed and valid_spec(state.spec))


def scoped(state):
    """Permit a checker snapshot only for a fully consumed prepared request."""
    scope = getattr(state, 'promotion_scope', None)
    return (enabled() and isinstance(scope, Scope) and scope.spec is state.spec
            and valid_spec(state.spec))


def capture(adapter, state, tool_name, value, session_id, task_id, turn_id):
    if not enabled():
        return
    with adapter._lock:
        if not _current(adapter, state, session_id, task_id, turn_id):
            return
        scope = state.promotion_scope
        if scope is None or scope.spec is not state.spec or tool_name != scope.spec.schema['name']:
            return
        state.completed_promotion = None
        check = state.completed_check
        if (not isinstance(value, dict) or type(value.get('exitCode')) is not int or value['exitCode'] != 0
                or value.get('changed') is not True or value.get('validated') is not True
                or value.get('route') != scope.spec.kind or value.get('resolvedArguments') != scope.resolved_input
                or not isinstance(check, dict) or value.get('hash') != check.get('hash')):
            return
        if (check.get('source') != 'incise-check' or not isinstance(check.get('hash'), str)
                or re.fullmatch(r'[0-9a-f]{64}', check['hash']) is None
                or check.get('status') not in {'clean', 'info', 'warning', 'error'}
                or type(check.get('finding_count')) is not int or check['finding_count'] < 0
                or not isinstance(check.get('findings'), list)):
            return
        count = 0
        for finding in check['findings']:
            if (not isinstance(finding, dict) or any(not isinstance(finding.get(key), str)
                    for key in ('code', 'severity', 'repair_class'))
                    or type(finding.get('count')) is not int or finding['count'] <= 0):
                return
            count += finding['count']
        if count != check['finding_count'] or (check['status'] == 'clean' and count):
            return
        verification = value.get('verification')
        raw_check = verification.get('report') if isinstance(verification, dict) else None
        if (not isinstance(verification, dict) or verification.get('source') != 'incise-check'
                or verification.get('verified') is not True or type(verification.get('exitCode')) is not int
                or verification['exitCode'] != 0 or not isinstance(raw_check, dict)
                or raw_check.get('hash') != check['hash'] or raw_check.get('status') != check['status']
                or not isinstance(raw_check.get('findings'), list)
                or len(raw_check['findings']) != count):
            return
        raw_counts = {}
        for finding in raw_check['findings']:
            if (not isinstance(finding, dict) or any(not isinstance(finding.get(key), str)
                    for key in ('code', 'severity', 'repair_class'))):
                return
            kind = tuple(finding[key] for key in ('code', 'severity', 'repair_class'))
            raw_counts[kind] = raw_counts.get(kind, 0) + 1
        if raw_counts != {tuple(finding[key] for key in ('code', 'severity', 'repair_class')): finding['count']
                           for finding in check['findings']}:
            return
        try:
            if (str(Path(value['path']).resolve()) != scope.path
                    or str(Path(check['path']).resolve()) != scope.path
                    or str(Path(raw_check['path']).resolve()) != scope.path):
                return
        except (OSError, ValueError, TypeError, KeyError):
            return
        report = {'status': 'applied', 'file': scope.path, 'operation': scope.spec.operation,
                  'resolved_input': copy.deepcopy(value['resolvedArguments']),
                  'structural_check': {key: copy.deepcopy(check[key])
                      for key in ('status', 'finding_count', 'findings')}}
        state.completed_promotion = Completed(scope, check, report)


def _bound(state, completed):
    return (isinstance(completed, Completed) and completed.scope is state.promotion_scope
            and completed.scope.spec is state.spec and completed.check is state.completed_check
            and set(completed.report) == {'status', 'file', 'operation', 'resolved_input', 'structural_check'}
            and completed.report['status'] == 'applied' and completed.report['operation'] == completed.scope.spec.operation
            and set(completed.report['structural_check']) == {'status', 'finding_count', 'findings'}
            and completed.report['file'] == completed.scope.path
            and completed.report['resolved_input'] == completed.scope.resolved_input
            and all(completed.report['structural_check'][key] == completed.check.get(key)
                    for key in ('status', 'finding_count', 'findings')))


def constraint(adapter, state, request, session_id, task_id, turn_id, model, base_url, api_mode):
    if (not enabled() or model != MODEL or not local_chat(base_url, api_mode)
            or not compatible_request(request)):
        return None
    with adapter._lock:
        if not _current(adapter, state, session_id, task_id, turn_id):
            return None
        completed = state.completed_promotion
        if not _bound(state, completed):
            return None
        try:
            text = json.dumps(completed.report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return None
    length = len(text.encode('ascii'))
    extra = request.get('extra_body', {})
    budgets = [part[key] for part in (request, extra)
               for key in ('max_tokens', 'max_completion_tokens') if key in part]
    if length > 2048 or not budgets or any(type(value) is not int or value < length + 1 for value in budgets):
        return None
    # Existing version-matched path safety and resulting-byte hash checks.
    if not adapter._completed_check_context(state, session_id, task_id, turn_id):
        return None
    with adapter._lock:
        if (not _current(adapter, state, session_id, task_id, turn_id)
                or state.completed_promotion is not completed
                or not _bound(state, completed)):
            return None
    if not adapter._completed_check_context(state, session_id, task_id, turn_id):
        return None
    with adapter._lock:
        if (not _current(adapter, state, session_id, task_id, turn_id)
                or state.completed_promotion is not completed or not _bound(state, completed)):
            return None
    return {**request, 'tool_choice': 'none', 'extra_body': {
        **extra, 'grammar': 'root ::= ' + json.dumps(text, ensure_ascii=True) + '\n', 'grammar_lazy': False}}
