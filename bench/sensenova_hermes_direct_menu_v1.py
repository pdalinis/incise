"""Inspect provider declarations, never normalized tool execution events."""


def missing_direct_tools(payload, required):
    declared = set()
    for tool in payload.get('tools', []):
        if not isinstance(tool, dict) or tool.get('type') != 'function':
            continue
        function = tool.get('function')
        if isinstance(function, dict) and isinstance(function.get('name'), str):
            declared.add(function['name'])
    return sorted(set(required) - declared)
