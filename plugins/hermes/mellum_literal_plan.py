"""Own bounded literal requests before resolving their targets with Incise readers."""
import json
from pathlib import Path
import re

from . import mellum_typed


def request_text(prompt):
    text = prompt.strip()
    if '\n' in text or '\r' in text:
        return None
    return re.sub(r'^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*', '', text, flags=re.I)


def title(value):
    text = value.strip()
    match = re.fullmatch(r'"([^"\r\n]+)"', text)
    if match:
        text = match[1]
    return text if text and len(text) <= 240 and not re.search(r'["\r\n.!?;]', text) else None


def body_literal(prompt):
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'(?:replace|rewrite)\s+(?:only\s+)?(?:the\s+)?(?:own\s+)?(?:body|content|text)\s+'
        r'(?:directly\s+)?(?:under|beneath)\s+(.+?)\s+with\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?'
        r'(?:\s+(?:keep\s+(.+?)\s+unchanged|preserve\s+(?:all\s+)?(?:its\s+|the\s+)?descendants)\s*[.!]?)?', text, re.I)
    if not match:
        return None
    section = title(match[1])
    child = title(match[3]) if match[3] is not None else None
    if not section or (match[3] is not None and not child) or child == section.split('>')[-1].strip():
        return None
    try:
        body = json.loads(match[2])
    except ValueError:
        return None
    if not isinstance(body, str) or not body.strip() or len(body) > 4000:
        return None
    return {'section': section, 'body': body, **({'preserved_child': child} if child else {})}


def metadata_literal(text):
    typed = mellum_typed.literal(text)
    if typed:
        return typed
    match = re.fullmatch(r'(?:set|update)\s+(?:the\s+)?frontmatter\s+(`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)\s+to\s+'
                         r'("(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9]\d*))\s*[.!]?', text, re.I)
    if not match or match[1].startswith('`') != match[1].endswith('`'):
        return None
    try:
        value = json.loads(match[2])
    except ValueError:
        return None
    if type(value) is int and abs(value) > 9007199254740991:
        return None
    kind = {str: 'string', int: 'integer', bool: 'boolean', type(None): 'null'}.get(type(value))
    return {'key': match[1].strip('`'), 'value': value, 'value_type': kind} if kind else None


def checkbox_literal(text):
    match = re.fullmatch(r'mark\s+"([^"\r\n]+)"\s+(?:as\s+)?(done|complete|completed|pending|checked|unchecked)\s+in\s+'
                         r'(.+?)(?:\.\s*preserve\s+the\s+nesting)?\s*[.!]?', text, re.I)
    if not match or match[1] != match[1].strip():
        return None
    heading = title(match[3])
    return {'kind': 'set-checked', 'list': heading, 'item': match[1],
            'checked': match[2].lower() not in {'pending', 'unchecked'}} if heading else None


def two_clauses(text):
    quote, escaped, parts, start, index = None, False, [], 0, 0
    while index < len(text):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == '\\' and quote == '"':
                escaped = True
            elif char == quote:
                quote = None
        elif char in {'"', '`'}:
            quote = char
        else:
            match = re.match(r'(?:,?\s+then\s+|\s+and\s+(?:then\s+)?)', text[index:], re.I)
            if match:
                parts.append(text[start:index].strip())
                index += len(match[0])
                start = index
                continue
        index += 1
    if quote:
        return None
    parts.append(text[start:].strip())
    return parts if len(parts) == 2 and all(parts) else None


def compound_literal(prompt):
    text = request_text(prompt)
    if not text:
        return None
    clauses = two_clauses(re.sub(r'\.\s*complete\s+both\s+edits\s*[.!]?$', '', text, flags=re.I))
    if not clauses:
        return None
    first_list, second_list = checkbox_literal(clauses[0]), checkbox_literal(clauses[1])
    first_meta, second_meta = metadata_literal(clauses[0]), metadata_literal(clauses[1])
    if first_list and second_meta:
        return [first_list, second_meta]
    if first_meta and second_list:
        return [first_meta, second_list]
    return None


def valid_hash(packet):
    return isinstance(packet, dict) and re.fullmatch('[a-f0-9]{64}', str(packet.get('hash', ''))) is not None


def prepare(prompt, cwd):
    """Resolve a complete plan without editing. Imported lazily after adapter load."""
    from . import safe_routed as host
    body, compound = body_literal(prompt), compound_literal(prompt)
    found = host.extract_markdown_path(prompt)
    if not found or not (body or compound):
        return None
    path = str((Path(cwd) / found).resolve())
    if host.safety.check_read(path):
        return None
    if body:
        packet = host._run_read('outline', path)
        if not valid_hash(packet):
            return None
        outline = host.parse_outline(str(packet.get('text', '')))
        section = host.resolve_outline_target(outline, body['section'])
        if not section or (body.get('preserved_child') and not any(
                entry.path == section + ' > ' + body['preserved_child'] for entry in outline)):
            return None
        arguments = {'section': section, 'text': body['body'], 'overwrite': True}
        return host.RouteSpec('section-replace-body', path,
            host._schema('section_replace_target', 'Apply the complete literal body replacement; supply no arguments.'),
            'section-replace-body', True, lambda _params: dict(arguments),
            'Incise resolved the parent, named child and exact user replacement text. Use section_replace_target once with no arguments; the host supplies every argument.',
            hash=packet['hash'], inspection=f"Host inspection: outline at input hash {packet['hash']}; unique section {json.dumps(section)}.")

    digest, operations = None, []
    for step in compound:
        if step.get('kind') == 'set-checked':
            summary = host._run_read('lists', path)
            if not valid_hash(summary):
                return None
            selected = host.resolve_list_entry(host.parse_list_summary(str(summary.get('text', ''))), step['list'])
            if not selected:
                return None
            address = {'heading': selected.heading, 'ordinal': selected.ordinal}
            packet = host._run_read('items', path, {'list': address})
            if not valid_hash(packet) or packet['hash'] != summary['hash']:
                return None
            try:
                items = [item for item in host.list_items(packet, selected) if item.text == step['item']]
            except ValueError:
                return None
            if len(items) != 1 or items[0].checked is None:
                return None
            if items[0].checked != step['checked']:
                operations.append({'operation': 'list-set-checked', 'arguments': {
                    'list': address, 'match': step['item'], 'checked': step['checked']}})
        else:
            packet = host._run_read('keys', path)
            binding = mellum_typed.bind(step, packet)
            if not binding:
                return None
            operations.append({'operation': 'frontmatter-set-typed', 'arguments': dict(binding['arguments'])})
        if digest is not None and packet['hash'] != digest:
            return None
        digest = packet['hash']
    if not operations:
        return None
    return host.RouteSpec('literal-compound', path,
        host._schema('literal_compound_target', 'Complete the entire literal request; the host owns the ordered operations and every argument. Supply no arguments.'),
        operations[0]['operation'], True, lambda _params: dict(operations[0]['arguments']),
        'Incise resolved the entire checkbox and typed-metadata request through its readers at one input hash. Use literal_compound_target once with no arguments; the host completes the guarded operations in the requested order. An already-correct checkbox is retained.',
        hash=digest, followups=lambda _params: [dict(op, arguments=dict(op['arguments'])) for op in operations[1:]],
        inspection=f'Host inspection: lists, items and keys agree at input hash {digest}; both targets are resolved.')
