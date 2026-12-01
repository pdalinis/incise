"""Narrow observer for newly created scalar YAML; existing document bytes stay exact."""
import re
import incise_ops


def document_matches(before, oracle, actual, operations):
    if actual == oracle:
        return True
    if not operations or any(op['op'] != 'frontmatter-set' for op in operations):
        return False
    if incise_ops.frontmatter_get(before)['state'] != 'absent' or not before or not actual.endswith(before):
        return False
    prefix = actual[:-len(before)]
    # Accept only the authorized new block and its separator; no comments,
    # directives, tags, nested values, duplicate keys or unrelated prose.
    if not re.fullmatch(r'---\n(?:[A-Za-z_][A-Za-z_0-9]*: [^\n]+\n)+---\n\n?', prefix):
        return False
    desired = {op['args']['key']: op['args']['value'] for op in operations}
    try:
        entries = incise_ops.frontmatter_get(actual)['keys']
    except ValueError:
        return False
    if len(entries) != len(desired) or {e['path'] for e in entries} != set(desired):
        return False
    for entry in entries:
        if entry['kind'] != 'scalar' or entry['type'] != 'string':
            return False
        raw = entry['value']
        # This authored screen uses simple strings without quotes or escapes.
        target = desired[entry['path']]
        if not isinstance(target, str) or raw not in (target, '"' + target + '"', "'" + target + "'"):
            return False
    return True
