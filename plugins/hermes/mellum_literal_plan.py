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


def metadata_delete_literal(prompt):
    """Own an entire explicit key deletion, without consuming other intent."""
    text = request_text(prompt)
    if not text:
        return None
    key = r'(`?[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*|\[\d+\])*`?)'
    match = re.fullmatch(
        r'(?:remove|delete|drop)\s+(?:the\s+)?' + key
        + r'\s+(?:key|entry)\s+(?:(?:entirely|completely)\s+)?from\s+(?:the\s+)?frontmatter\s*[.!]?',
        text, re.I)
    if not match:
        match = re.fullmatch(
            r'(?:remove|delete|drop)\s+(?:the\s+)?frontmatter\s+(?:key|entry)\s+'
            + key + r'\s*[.!]?', text, re.I)
    if not match or match[1].startswith('`') != match[1].endswith('`'):
        return None
    return {'key': match[1].strip('`')}


def prepare_metadata_delete(request, path):
    from . import safe_routed as host
    packet = host._run_read('keys', path)
    if not valid_hash(packet):
        return None
    matches = [entry for entry in host.frontmatter_entries(packet) if entry['path'] == request['key']]
    if len(matches) != 1:
        return None
    key = matches[0]['path']
    return host.RouteSpec('frontmatter-delete', path,
        host._schema('frontmatter_delete_target',
            'Delete the complete frontmatter key resolved by Incise. The host owns the exact key; supply no arguments.'),
        'frontmatter-delete', True, lambda _params: {'key': key},
        'Incise resolved the entire deletion request through its keys reader. Use frontmatter_delete_target '
        'once with no arguments; the host supplies the existing key and guarded input hash. '
        'Report the actual operation and checker result without inferring a remaining-key count.',
        hash=packet['hash'],
        inspection=f'Host inspection: keys at input hash {packet["hash"]}; unique existing key {json.dumps(key)}.')


def nested_checkbox_literal(text):
    """Own a complete task-state change with an explicit preserved parent."""
    text = request_text(text)
    if not text:
        return None
    def name(raw):
        raw = raw.strip()
        quoted = re.fullmatch(r'(?:"([^"\r\n]+)"|“([^”\r\n]+)”)', raw)
        value = (quoted[1] or quoted[2]) if quoted else raw
        if (not value or value != value.strip() or len(value) > 240 or re.search(r'["“”\r\n]', value)
                or (not quoted and (re.search(r'[.,:;!?]', value) or re.search(
                    r'\b(?:and|or|if|unless|when|then|also|not|before|after|wait|ask)\b', value, re.I)))):
            return None
        return value
    tail = r'\.\s*(?:keep|leave|retain)\s+it\s+nested\s+(?:under|beneath)\s+(.+?)\s*[.!]?'
    match = re.fullmatch(r'(?:in|under|within)\s+(.+?),\s*(?:mark|set|make)\s+(.+?)\s+'
        r'(?:(?:as|to)\s+)?(done|complete|completed|checked|unchecked|pending)' + tail, text, re.I)
    if match:
        heading, item, state, parent = name(match[1]), name(match[2]), match[3], name(match[4])
    else:
        match = re.fullmatch(r'(?:mark|set|make)\s+(.+?)\s+(?:(?:as|to)\s+)?'
            r'(done|complete|completed|checked|unchecked|pending)\s+(?:in|under|within)\s+(.+?)' + tail, text, re.I)
        if match:
            heading, item, state, parent = name(match[3]), name(match[1]), match[2], name(match[4])
        else:
            match = re.fullmatch(r'(?:in|under|within)\s+(.+?),\s*(check|uncheck|tick|untick|complete)\s+(.+?)' + tail, text, re.I)
            if not match:
                return None
            heading, item, state, parent = name(match[1]), name(match[3]), match[2], name(match[4])
    if not heading or not item or not parent or item == parent:
        return None
    return {'kind': 'set-checked', 'list': heading, 'item': item,
            'checked': state.lower() not in {'pending', 'unchecked', 'uncheck', 'untick'}, 'required_parent': parent}


def checkbox_literal(text):
    match = re.fullmatch(r'mark\s+"([^"\r\n]+)"\s+(?:as\s+)?(done|complete|completed|pending|checked|unchecked)\s+in\s+'
                         r'(.+?)(?:\.\s*(?:keep|preserve)\s+the\s+(?:nesting|hierarchy))?\s*[.!]?', text, re.I)
    if not match or match[1] != match[1].strip():
        return None
    if not match[3].strip().startswith('"') and re.search(
            r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|except)\b', match[3], re.I):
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


def section_compound_literal(prompt):
    text = request_text(prompt)
    clauses = two_clauses(text) if text else None
    if not clauses:
        return None
    rename = re.fullmatch(r'rename\s+(.+?)\s+to\s+(.+?)\s*[.!]?', clauses[0], re.I)
    append = re.fullmatch(r'append\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+(?:the\s+)?renamed\s+'
                          r'(?:section|heading)\s*[.!]?(?:\s+preserve\s+(.+?)\s*[.!]?)?', clauses[1], re.I)
    if not rename or not append:
        return None
    section, heading = title(rename[1]), title(rename[2])
    child = title(append[2]) if append[2] is not None else None
    if not section or not heading or '>' in heading or (append[2] is not None and not child):
        return None
    try:
        payload = json.loads(append[1])
    except ValueError:
        return None
    if not isinstance(payload, str) or not payload or payload != payload.strip() or len(payload) > 4000 or '\n' in payload or '\r' in payload:
        return None
    return {'section': section, 'heading': heading, 'text': payload,
            **({'preserved_child': child} if child else {})}


def prepare_section_compound(request, path):
    from . import safe_routed as host
    packet = host._run_read('outline', path)
    if not valid_hash(packet):
        return None
    outline = host.parse_outline(str(packet.get('text', '')))
    target = host.resolve_outline_target(outline, request['section'])
    if not target:
        return None
    parent, separator, old_heading = target.rpartition(' > ')
    if request['heading'] == (old_heading if separator else target):
        return None
    renamed = parent + separator + request['heading']
    if any(entry.path == renamed for entry in outline):
        return None
    if request.get('preserved_child') and sum(
            entry.path == target + ' > ' + request['preserved_child'] for entry in outline) != 1:
        return None
    first = {'section': target, 'heading': request['heading']}
    second = {'section': renamed, 'text': request['text']}
    return host.RouteSpec('literal-compound', path,
        host._schema('literal_compound_target', 'Complete the entire literal request; the host owns the ordered operations and every argument. Supply no arguments.'),
        'section-rename', True, lambda _params: dict(first),
        'Incise resolved the complete rename and append request through its outline reader. Use literal_compound_target once with no arguments; the host renames the section then appends the exact text to its new full path, preserving descendants. Both operations use guarded hashes and the existing compound rollback.',
        hash=packet['hash'], followups=lambda _params: [{'operation': 'section-append', 'arguments': dict(second)}],
        inspection=f'Host inspection: outline at input hash {packet["hash"]}; unique section {json.dumps(target)} and unoccupied destination {json.dumps(renamed)}.')


def conditional_append_literal(prompt):
    """Bind a complete positive heading or direct-child existence condition."""
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'if\s+(?:a|the)\s+heading\s+(?:named\s+)?"([^"\r\n]+)"\s+exists,\s*'
        r'append\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+it\.\s*otherwise\s+leave\s+'
        r'(?:everything|(?:the\s+)?file)\s+unchanged\s*[.!]?', text, re.I)
    child = None
    if match:
        section, literal = match[1], match[2]
        if title(section) != section or '>' in section:
            return None
    else:
        match = re.fullmatch(
            r"(?:only\s+)?if\s+(.+?)\s+(?:still\s+)?contains\s+(?:a|the)\s+(.+?)\s+child,\s*"
            r'append\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+(.+?)[’\']s\s+own\s+body\.\s*'
            r"otherwise\s+leave\s+(?:everything\s+alone|(?:the\s+)?file\s+unchanged)\s*[.!]?", text, re.I)
        if not match:
            return None
        section, child, owner = (title(match[index]) for index in (1, 2, 4))
        if (not section or not child or owner != section or '>' in child
                or any(not match[index].startswith('"') and (
                    re.search(r'[,?:]', match[index]) or re.search(
                        r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b', match[index], re.I))
                       for index in (1, 2, 4))):
            return None
        literal = match[3]
    try:
        payload = json.loads(literal)
    except ValueError:
        return None
    if (not isinstance(payload, str) or not payload or payload != payload.strip()
            or len(payload) > 4000 or '\n' in payload or '\r' in payload):
        return None
    return {'kind': 'append', 'section': section, 'text': payload,
            **({'required_child': child} if child else {})}


def task_literal(text):
    nested = nested_checkbox_literal(text)
    if nested:
        return nested
    def name(raw):
        quoted = re.fullmatch(r'(?:"([^"\r\n]+)"|“([^”\r\n]+)”)', raw.strip())
        value = title('"' + (quoted[1] or quoted[2]) + '"') if quoted else title(raw)
        if (not value or (not quoted and (re.search(r'[,:]', raw) or re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', raw, re.I)))):
            return None
        return value
    match = re.fullmatch(
        r'(?:delete|remove)\s+(?:the\s+)?nested\s+(.+?)\s+task\s+from\s+(.+?),\s*'
        r'(?:retaining|keeping|preserving)\s+(.+?)\s+and\s+(.+?)\s*[.!]?', text, re.I)
    if match:
        item, heading, first, second = (name(match[index]) for index in (1, 2, 3, 4))
        if (not all((item, heading, first, second)) or len({item, first, second}) != 3
                or any(value != value.strip() or re.match(r'^(?:[-+*]\s|\[[ xX]\]\s)', value)
                       for value in (item, first, second))):
            return None
        return {'kind': 'remove-task', 'list': heading, 'item': item,
                'nested': True, 'preserve_items': [first, second]}
    match = re.fullmatch(
        r'(?:append|add)\s+(?:(?:an?|the)\s+)?(unchecked|checked)\s+"([^"\r\n]+)"\s+'
        r'task\s+to\s+(?:the\s+)?(.+?)\s*[.!]?', text, re.I)
    if match:
        heading, payload = name(match[3]), match[2]
        if not heading or payload != payload.strip() or len(payload) > 4000:
            return None
        return {'kind': 'add-task', 'list': heading, 'text': payload,
                'position': 'end', 'checked': match[1].lower() == 'checked'}
    match = re.fullmatch(
        r'(?:delete|remove|drop)\s+(.+?)\s+from\s+(.+?)\s+while\s+(?:keeping|preserving)\s+'
        r'the\s+other\s+(?:ordered\s+)?items\s+in\s+order\s*[.!]?', text, re.I)
    if match:
        item, heading = name(match[1]), name(match[2])
        return ({'kind': 'remove-item', 'list': heading, 'item': item}
                if item and heading and item == item.strip() and heading == heading.strip() else None)
    match = re.fullmatch(
        r'in\s+(.+?),\s*(?:place|insert|add)\s+"([^"\r\n]+)"\s+after\s+(.+?)\s+and\s+before\s+(.+?)\s*[.!]?',
        text, re.I)
    if match:
        heading, after, before = name(match[1]), name(match[3]), name(match[4])
        if not heading or not after or not before or match[2] != match[2].strip():
            return None
        return {'kind': 'add-item', 'list': heading, 'text': match[2], 'after': after, 'before': before}
    match = re.fullmatch(
        r'make\s+"([^"\r\n]+)"\s+(checked|unchecked)\s+(?:under|in)\s+(.+?);\s*'
        r'leave\s+(?:the\s+)?(.+?)\s+list\s+alone\s*[.!]?', text, re.I)
    if match:
        heading, preserved = name(match[3]), name(match[4])
        if match[1] != match[1].strip() or not heading or not preserved:
            return None
        return {'kind': 'set-checked', 'list': heading, 'item': match[1],
                'checked': match[2].lower() == 'checked', 'preserve_list': preserved}
    match = re.fullmatch(
        r'(?:change|set)\s+(.+?)\s+(?:back\s+)?to\s+(checked|unchecked)\s+in\s+(.+?)'
        r'(?:,\s*keeping\s+every\s+task\s+in\s+its\s+current\s+position)?\s*[.!]?', text, re.I)
    if match:
        item, heading = name(match[1]), name(match[3])
        return {'kind': 'set-checked', 'list': heading, 'item': item, 'checked': match[2].lower() == 'checked'} if item and heading else None
    match = re.fullmatch(
        r'(?:delete|remove|drop)\s+(?:the\s+)?(.+?)\s+task\s+only\.\s*'
        r'(?:keep|preserve)\s+(?:the\s+)?rest\s+of\s+(.+?)\s*[.!]?', text, re.I)
    if match:
        item, heading = name(match[1]), name(match[2])
        return {'kind': 'remove-task', 'list': heading, 'item': item} if item and heading else None
    return None


def atomic_literal(prompt):
    """Own complete literal operations only; never bind part of a request."""
    text = request_text(prompt)
    if not text:
        return None
    task = task_literal(text)
    if task:
        return task
    conditional = conditional_append_literal(prompt)
    if conditional:
        return conditional
    rename = re.fullmatch(
        r'rename\s+(?:the\s+)?(.+?)\s+to\s+(.+?)'
        r'(?:\s+and\s+(?:retain|keep|preserve)\s+(?:its|the)\s+body\s+and\s+'
        r'(?:all\s+(?:its\s+)?)?descendants)?\s*[.!]?', text, re.I)
    if rename:
        source = rename[1].strip()
        source = re.sub(r'\s+(?:project\s+)?(?:section|heading)$', '', source, flags=re.I)
        section, heading = title(source), title(rename[2])
        if (section and heading and '>' not in heading and all(
                value.strip().startswith('"') or not re.search(
                    r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', value, re.I)
                for value in (source, rename[2]))):
            return {'kind': 'rename', 'section': section, 'heading': heading}
        return None
    checked = checkbox_literal(text)
    if checked:
        return checked
    unchecked = re.fullmatch(r'mark\s+"([^"\r\n]+)"\s+(?:as\s+)?not\s+done\s+in\s+'
                             r'(.+?)(?:\.\s*preserve\s+the\s+nesting)?\s*[.!]?', text, re.I)
    if unchecked and unchecked[1] == unchecked[1].strip() and title(unchecked[2]):
        return {'kind': 'set-checked', 'list': title(unchecked[2]), 'item': unchecked[1], 'checked': False}
    match = re.fullmatch(r'(?:delete|remove)\s+(?:the\s+)?(.+?)\s+(?:section|heading)\s+'
                         r'(?:and\s+all\s+(?:of\s+)?its\s+descendants|including\s+all\s+its\s+descendants)\s*[.!]?'
                         r'(?:\s+(?:leave|keep)\s+(?:all\s+)?(?:the\s+)?other\s+'
                         r'(?:sections|headings|projects)\s+intact\s*[.!]?)?', text, re.I)
    if match and title(match[1]):
        return {'kind': 'delete-subtree', 'section': title(match[1])}
    match = re.fullmatch(r'(?:delete|remove)\s+(?:only\s+)?(?:the\s+)?task\s+'
                         r'(?:whose\s+text\s+is\s+|named\s+)?"([^"\r\n]+)"\s+'
                         r'(?:from|under|in)\s+(.+?)\s*[.!]?', text, re.I)
    if (match and match[1] == match[1].strip() and title(match[2])
            and (match[2].strip().startswith('"') or not re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', match[2], re.I))):
        return {'kind': 'remove-task', 'list': title(match[2]), 'item': match[1]}
    match = re.fullmatch(r'(?:add|insert|append)\s+"([^"\r\n]+)"\s+(?:to|at)\s+(?:the\s+)?'
                         r'(end|bottom|start|beginning|top)\s+of\s+(?:the\s+)?task\s+list\s+'
                         r'(?:under|beneath|in)\s+(.+?)\s*[.!]?', text, re.I)
    if match:
        heading = title(match[3])
        if heading and match[1] == match[1].strip():
            return {'kind': 'add-task', 'list': heading, 'text': match[1],
                    'position': 'end' if match[2].lower() in {'end', 'bottom'} else 'start'}
        return None
    match = re.fullmatch(r'under\s+(.+?),\s*(?:insert|add)\s+"([^"\r\n]+)"\s+'
                         r'(?:(?:immediately|directly)\s+)?after\s+"([^"\r\n]+)"'
                         r'(?:\s+at\s+the\s+same\s+(?:indentation|depth))?\s*[.!]?', text, re.I)
    if match:
        heading = title(match[1])
        if heading and match[2] == match[2].strip() and match[3] == match[3].strip():
            return {'kind': 'add-item', 'list': heading, 'text': match[2], 'after': match[3]}
        return None
    match = re.fullmatch(r'append\s+(?:this\s+(?:exact\s+)?(?:sentence|line|text)\s+)?to\s+'
                         r'(.+?):\s*"([^"\r\n]+)"\s*[.!]?'
                         r'(?:\s+preserve\s+(.+?)\s*[.!]?)?', text, re.I)
    if (match and title(match[1]) and match[2] == match[2].strip()
            and (match[3] is None or (title(match[3]) and (
                match[3].strip().startswith('"') or not re.search(
                    r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', match[3], re.I))))):
        return {'kind': 'append', 'section': title(match[1]), 'text': match[2],
                **({'preserved_child': title(match[3])} if match[3] is not None else {})}
    match = re.fullmatch(r'move\s+(.+?)\s+up\s+to\s+heading\s+level\s+([1-6]),\s*'
                         r'moving\s+its\s+(.+?)\s+subsection\s+together\s+with\s+it\s*[.!]?', text, re.I)
    if match:
        section, descendant = title(match[1]), title(match[3])
        if (section and descendant and all(value.strip().startswith('"') or (not re.search(r'[,:]', value)
                and not re.search(r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b', value, re.I))
                for value in (match[1], match[3]))):
            return {'kind': 'set-level', 'section': section, 'level': int(match[2]),
                    'requiredDescendant': descendant, 'direction': 'up'}
        return None
    match = re.fullmatch(r'(?:make|set)\s+(.+?)\s+(?:to\s+)?(?:a\s+)?level-([1-6])\s+heading'
                         r'(?:,\s*(?:retaining|keeping)\s+(?:its|the)\s+text)?\s*[.!]?', text, re.I)
    if match and title(match[1]):
        return {'kind': 'set-level', 'section': title(match[1]), 'level': int(match[2])}
    match = re.fullmatch(r'under\s+(.+?),\s*(?:create|add|insert)\s+(?:a\s+)?(first|last|final)\s+'
                         r'(?:child\s+(?:section|heading)|subsection)\s+(?:called|named)\s+"([^"\r\n]+)"\s+'
                         r'(?:containing(?:\s+only)?|with\s+(?:the\s+)?(?:body|text))\s+"([^"\r\n]*)"\s*[.!]?', text, re.I)
    if match:
        section = title(match[1])
        if (section and title(match[3]) == match[3] and (match[1].strip().startswith(('"', '“')) or (
                not re.search(r'[,:]', match[1]) and not re.search(
                    r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b', match[1], re.I)))):
            return {'kind': 'insert-child', 'section': section, 'heading': match[3],
                    'position': 'first-child' if match[2].lower() == 'first' else 'last-child', 'body': match[4]}
        return None
    match = re.fullmatch(r'(?:create|add|insert)\s+(?:a\s+)?(first|last|final)\s+'
                         r'(?:child\s+(?:section|heading)|subsection)\s+(?:called|named)\s+"([^"\r\n]+)"\s+'
                         r'(?:inside|under|within)\s+(.+?),\s*(?:containing(?:\s+only)?|with\s+(?:the\s+)?(?:body|text))'
                         r'\s+"([^"\r\n]*)"\s*[.!]?', text, re.I)
    if match and title(match[3]) and title(match[2]) == match[2]:
        return {'kind': 'insert-child', 'section': title(match[3]), 'heading': match[2],
                'position': 'first-child' if match[1].lower() == 'first' else 'last-child', 'body': match[4]}
    return None


def preserved_list_matches(path, label):
    """Match a preservation label with only an omitted generic list noun."""
    actual = [part.strip().lower() for part in path.split('>')]
    wanted = [part.strip().lower() for part in label.split('>')]
    if not all(actual) or not all(wanted) or len(actual) < len(wanted):
        return False
    leaf = lambda value: re.sub(r'\s+(?:tasks|checklist|list)$', '', value)
    return all(leaf(part) == leaf(actual[len(actual) - len(wanted) + index])
               if index == len(wanted) - 1 else part == actual[len(actual) - len(wanted) + index]
               for index, part in enumerate(wanted))


def level_outline(text):
    """Retain actual numeric heading levels and ancestry across skipped levels."""
    stack, entries = [], []
    for line in text.splitlines():
        match = re.fullmatch(r'( {2,})(.*?)\s{3}\((?:body|no body of its own)(?:, .*?)?\)', line)
        if not match:
            continue
        level, heading = len(match[1]) / 2, match[2].strip()
        if not level.is_integer() or not 1 <= level <= 6 or not heading:
            return None
        level = int(level)
        while stack and stack[-1]['level'] >= level:
            stack.pop()
        entries.append({'path': ' > '.join([entry['heading'] for entry in stack] + [heading]),
                        'heading': heading, 'level': level})
        stack.append({'heading': heading, 'level': level})
    return entries


def prepare_atomic(request, path, *, packet=None):
    from . import safe_routed as host
    kind = request['kind']
    if kind in {'append', 'rename', 'set-level', 'insert-child', 'delete-subtree'}:
        if packet is None:
            packet = host._run_read('outline', path)
        if not valid_hash(packet):
            return None
        levels = (level_outline(str(packet.get('text', '')))
                  if kind == 'set-level' and request.get('requiredDescendant') else None)
        if kind == 'set-level' and request.get('requiredDescendant') and levels is None:
            return None
        outline = ([host.OutlineEntry(entry['path'], entry['heading']) for entry in levels]
                   if levels is not None else host.parse_outline(str(packet.get('text', ''))))
        target = host.resolve_outline_target(outline, request['section'])
        if not target:
            return None
        if kind == 'set-level' and request.get('requiredDescendant'):
            parts = [part.strip() for part in request['requiredDescendant'].split('>')]
            descendants = [entry for entry in levels if entry['path'].startswith(target + ' > ')
                           and entry['path'].split(' > ')[-len(parts):] == parts]
            current = next(entry['level'] for entry in levels if entry['path'] == target)
            if len(descendants) != 1 or (request.get('direction') == 'up' and request['level'] >= current):
                return None
        if request.get('preserved_child') and sum(
                entry.path == target + ' > ' + request['preserved_child'] for entry in outline) != 1:
            return None
        if request.get('required_child') and not any(
                entry.path == target + ' > ' + request['required_child'] for entry in outline):
            return None
        if kind == 'append':
            route, name, operation = 'section-append', 'section_append_target', 'section-append'
            arguments = {'section': target, 'text': request['text']}
        elif kind == 'rename':
            parent, separator, old_heading = target.rpartition(' > ')
            renamed = parent + separator + request['heading']
            if request['heading'] == (old_heading if separator else target) or any(
                    entry.path == renamed for entry in outline):
                return None
            route, name, operation = 'section-rename', 'section_rename_target', 'section-rename'
            arguments = {'section': target, 'heading': request['heading']}
        elif kind == 'set-level':
            route, name, operation = 'section-set-level-target', 'section_set_level_target', 'section-set-level'
            arguments = {'section': target, 'level': request['level'], 'subtree': True}
        elif kind == 'delete-subtree':
            route, name, operation = 'section-delete-target', 'section_delete_target', 'section-delete'
            arguments = {'section': target, 'subtree': True}
        else:
            route, name, operation = 'section-insert', 'section_insert_target', 'section-insert'
            arguments = {'section': target, 'heading': request['heading'], 'position': request['position'], 'body': request['body']}
        readers = 'outline'
    else:
        summary = host._run_read('lists', path)
        if not valid_hash(summary):
            return None
        entries = host.parse_list_summary(str(summary.get('text', '')))
        selected = host.resolve_list_entry(entries, request['list'])
        if not selected:
            return None
        if kind == 'set-checked' and request.get('preserve_list'):
            protected = [entry for entry in entries if preserved_list_matches(entry.heading, request['preserve_list'])]
            if len(protected) != 1 or (protected[0].heading, protected[0].ordinal) == (selected.heading, selected.ordinal):
                return None
        address = {'heading': selected.heading, 'ordinal': selected.ordinal}
        packet = host._run_read('items', path, {'list': address})
        if not valid_hash(packet) or packet['hash'] != summary['hash']:
            return None
        try:
            items = host.list_items(packet, selected)
            matches = [] if kind == 'add-task' else [item for item in items
                       if item.text == request['item' if kind in {'set-checked', 'remove-task', 'remove-item'} else 'after']]
        except ValueError:
            return None
        if kind == 'add-task':
            if not any(item.checked is not None for item in items) or any(
                    item.text == request['text'] for item in items):
                return None
        elif len(matches) != 1:
            return None
        if kind == 'set-checked' and request.get('required_parent'):
            parents = [item for item in items if item.text == request['required_parent']]
            if len(parents) != 1:
                return None
            parent = parents[0]
            if (items.index(parent) >= items.index(matches[0]) or matches[0].parent != items.index(parent)
                    or matches[0].depth <= parent.depth):
                return None
        if kind == 'add-item' and 'before' in request:
            following = [item for item in items if item.text == request['before']]
            if len(following) != 1 or any(item.text == request['text'] for item in items):
                return None
            next_sibling = next((item for item in items[items.index(matches[0]) + 1:]
                                 if item.depth <= matches[0].depth), None)
            if (next_sibling is not following[0] or following[0].depth != matches[0].depth
                    or following[0].parent != matches[0].parent):
                return None
        target, readers = selected.heading, 'lists and items'
        if kind == 'set-checked':
            if matches[0].checked is None or matches[0].checked == request['checked']:
                return None
            route, name, operation = 'list-set-checked-target', 'list_set_checked_target', 'list-set-checked'
            arguments = {'list': address, 'match': request['item'], 'checked': request['checked']}
        elif kind in {'remove-task', 'remove-item'}:
            index = items.index(matches[0])
            if ((kind == 'remove-task' and matches[0].checked is None)
                    or (index + 1 < len(items) and items[index + 1].depth > matches[0].depth)):
                return None
            if request.get('nested') and (matches[0].depth <= 0 or matches[0].parent is None):
                return None
            if any(label == request['item'] or sum(item.text == label for item in items) != 1
                   for label in request.get('preserve_items', [])):
                return None
            route, name, operation = 'list-remove-target', 'list_remove_target', 'list-remove-item'
            arguments = {'list': address, 'match': request['item']}
        else:
            route, name, operation = 'list-append-target', 'list_append_target', 'list-add-item'
            arguments = {'list': address, 'text': request['text']}
            arguments.update({'position': request['position'], 'checked': request.get('checked', False)} if kind == 'add-task'
                             else {'after': request['after']})
    return host.RouteSpec(route, path,
        host._schema(name, 'Apply the complete literal request to the target resolved by Incise. The host owns every argument; supply no arguments.'),
        operation, True, lambda _params: dict(arguments),
        f'Incise resolved the entire literal request through its {readers} readers. Use {name} once with no arguments; the host supplies the exact operation, address, values and input hash.',
        hash=packet['hash'], inspection=f'Host inspection: {readers} at input hash {packet["hash"]}; unique target {json.dumps(target)}.')

def prepare_child_condition(prompt, cwd):
    """Resolve an owned direct-child predicate with one actual outline read.

    Return a prepared edit or an observed no-edit policy. Unknown or ambiguous
    conditions retain the caller's existing conservative prerequisite policy.
    """
    from . import safe_routed as host
    request = conditional_append_literal(prompt)
    if not request or not request.get('required_child'):
        return None
    found = host.extract_markdown_path(prompt)
    if not found:
        return None
    path = str((Path(cwd) / found).resolve())
    if host.safety.check_read(path):
        return None
    packet = host._run_read('outline', path)
    if not valid_hash(packet):
        return None
    outline = host.parse_outline(str(packet.get('text', '')))
    target = host.resolve_outline_target(outline, request['section'])
    if not target:
        return None
    child_path = target + ' > ' + request['required_child']
    if any(entry.path == child_path for entry in outline):
        spec = prepare_atomic(request, path, packet=packet)
        return (spec, None) if spec else None
    observation = {'path': path, 'hash': packet['hash'], 'section': target,
                   'child': request['required_child'], 'direct_child_exists': False}
    policy = host.request_policy.RequestPolicy(
        'The host inspected the actual outline at the recorded input hash. The selected section '
        'has no direct child with the requested heading. The condition is unmet; no edit was '
        'performed. Briefly report that outcome and that the file was left unchanged. '
        'Do not claim a structural check or a model-issued inspection. Host observation: '
        + json.dumps(observation, ensure_ascii=False), reply_only=True)
    return None, policy


def valid_hash(packet):
    return isinstance(packet, dict) and re.fullmatch('[a-f0-9]{64}', str(packet.get('hash', ''))) is not None


def prepare(prompt, cwd):
    """Resolve a complete plan without editing. Imported lazily after adapter load."""
    from . import safe_routed as host
    body, compound, atomic = body_literal(prompt), compound_literal(prompt), atomic_literal(prompt)
    section_compound = section_compound_literal(prompt)
    deletion = metadata_delete_literal(prompt)
    found = host.extract_markdown_path(prompt)
    if not found or not (body or compound or atomic or section_compound or deletion):
        return None
    path = str((Path(cwd) / found).resolve())
    if host.safety.check_read(path):
        return None
    if deletion:
        return prepare_metadata_delete(deletion, path)
    if section_compound:
        return prepare_section_compound(section_compound, path)
    if atomic:
        return prepare_atomic(atomic, path)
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


def repeated_target_clarification(text):
    """Recognize a whole rename with an explicit matching-target ambiguity clause."""
    if not text or re.search(r'[\r\n]', text):
        return None
    match = re.fullmatch(
        r'rename\s+(?:the\s+)?(.+?)(?:\s+(?:section|heading))?\s+to\s+"([^"\r\n]+)"\.\s*'
        r'if\s+multiple\s+(?:sections|headings)\s+match\s+(.+?),\s*ask\s+(?:me\s+)?which\s+full\s+'
        r'heading\s+path\s+I\s+mean\s+and\s+wait\s+without\s+editing\s*[.!]?', text, re.I)
    if not match:
        return None
    target, replacement = title(match[1]), title(match[2])
    if (not target or target != title(match[3]) or not replacement or match[2] != match[2].strip()
            or not all(value.strip().startswith('"') or (not re.search(r'[,:]', value) and not re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b', value, re.I))
                for value in (match[1], match[3]))):
        return None
    return {'kind': 'rename', 'section': target, 'heading': replacement}


def clarification_observation(prompt, cwd):
    """Own a conditional rename and resolve positive ambiguity through outline."""
    from . import safe_routed as host
    text = request_text(prompt)
    if not text:
        return None
    match = re.fullmatch(
        r'rename\s+(?:the\s+)?(.+?)\s+(?:(?:section|heading)\s+)?to\s+"([^"\r\n]+)"\.\s*'
        r'(?:if\s+more\s+than\s+one\s+(?:section|heading)\s+matches,\s*ask\s+me\s+which\s+one;\s*'
        r'do\s+not\s+guess|ask\s+(?:me\s+)?which\s+(?:section|heading)\s+I\s+mean\s+'
        r'if\s+there\s+are\s+multiple\s+matches;\s*leave\s+the\s+file\s+'
        r'(?:alone|unchanged)\s+until\s+clarified)\s*[.!]?', text, re.I)
    repeated = repeated_target_clarification(text)
    if not match and not repeated:
        return None
    target, replacement = ((repeated['section'], repeated['heading']) if repeated
                           else (title(match[1]), title(match[2])))
    found = host.extract_markdown_path(prompt)
    if not target or not replacement or not found:
        return None
    path = str((Path(cwd) / found).resolve())
    if host.safety.check_read(path):
        return None
    packet = host._run_read('outline', path)
    if not valid_hash(packet):
        return None
    parts = [part.strip() for part in target.split('>')]
    if not all(parts):
        return None
    candidates = [entry.path for entry in host.parse_outline(str(packet.get('text', '')))
                  if entry.path.split(' > ')[-len(parts):] == parts]
    if len(candidates) < 2 or len(set(candidates)) != len(candidates):
        return None
    question = ('Which section should I rename to ' + json.dumps(replacement, ensure_ascii=False)
                + ': ' + ' or '.join(json.dumps(candidate, ensure_ascii=False) for candidate in candidates) + '?')
    return {'path': path, 'hash': packet['hash'], 'heading': target,
            'replacement': replacement, 'candidates': candidates, 'question': question}
