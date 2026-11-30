"""CPU research prototype for append-only deferred schemas, not a Pi integration.

Only supports a stable initial tool set and strictly extending source history.
Unsupported lifecycle changes refuse instead of silently altering declarations.
"""
from __future__ import annotations

import copy
import json


def tool_map(tools):
    result = {}
    for tool in tools:
        function = tool.get('function', {})
        name = function.get('name')
        if tool.get('type') != 'function' or not isinstance(name, str) or name in result:
            raise ValueError('Require uniquely named function tools')
        if 'defer_loading' in tool or 'defer_loading' in function:
            raise ValueError('Source declarations must not already defer loading')
        result[name] = tool
    return result


class DeferredSchemaHistory:
    def __init__(self):
        self.static = None
        self.previous = []
        self.transformed = []
        self.dynamic = []

    def append(self, request):
        """Return a copy; never mutate retained inputs or execute model calls.

        Definitions move into the newest tool response when active dynamic
        tools change. Prior transformed responses retain their exact contents.
        Runtime dispatch, source guards and tool masking are not implemented
        here and must be qualified separately before any product adoption.
        """
        value = copy.deepcopy(request)
        tools = tool_map(value['tools'])
        source = value['messages']
        if not isinstance(source, list) or not source or any(not isinstance(m, dict) for m in source):
            raise ValueError('Require a nonempty retained message history')
        static = self.static if self.static is not None else copy.deepcopy(tools)
        if any(tools.get(name) != declaration for name, declaration in static.items()):
            raise ValueError('Initial tool removal or schema change is outside this prototype')
        if source[:len(self.previous)] != self.previous or len(source) <= len(self.previous):
            raise ValueError('Require strictly extending source history without compaction or rewrites')
        dynamic = [declaration for name, declaration in tools.items() if name not in static]
        messages = copy.deepcopy(self.transformed + source[len(self.previous):])
        if dynamic != self.dynamic:
            latest = messages[-1]
            if latest.get('role') != 'tool' or not isinstance(latest.get('content'), str):
                raise ValueError('A schema transition must end in a complete text tool response')
            definitions = '\n'.join(json.dumps(tool['function'], ensure_ascii=False) for tool in dynamic)
            latest['content'] += (
                '\n\nFocused tool availability update: only the following focused tools are active. '
                'Earlier focus bindings are no longer active; a new edit requires a current inspected target.\n'
                '<additional_tools>\n' + definitions + '\n</additional_tools>')
        # Keep the initial declaration order even if a host reorders its menu.
        value['tools'] = copy.deepcopy(list(static.values()))
        for tool in dynamic:
            deferred = copy.deepcopy(tool)
            deferred['function']['defer_loading'] = True
            value['tools'].append(deferred)
        value['messages'] = messages
        # Commit state only after every validation above succeeds.
        self.static = static
        self.previous = copy.deepcopy(source)
        self.transformed = copy.deepcopy(messages)
        self.dynamic = copy.deepcopy(dynamic)
        return value
