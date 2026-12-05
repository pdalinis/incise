"""Private complete literal cell binding; default source-selector semantics stay intact."""
import json
from pathlib import Path
import re

from .mellum_literal_plan import request_text, title, valid_hash


def bare_pipe(text):
    index = 0
    while index < len(text):
        if text[index] == '\\':
            index += 2
        elif text[index] == '|':
            return True
        else:
            index += 1
    return False


def literal_row_add(prompt):
    """Own one complete unquoted row, positional or labelled by inspected columns."""
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'add\s+(?:this|an?)\s+(?:[A-Za-z][A-Za-z-]*\s+)?(?:entry|row)\s+'
        r'at\s+the\s+end\s+of\s+(.+?):\s*(.+?)\s*\.?', text, re.I)
    named = False
    if not match:
        match = re.fullmatch(
            r'(?:append|add)\s+an?\s+(.+?)\s+row\s+with\s+(.+?)\s*\.?', text, re.I)
        named = True
    if not match:
        return None
    heading = title(match[1])
    values = [value.strip() for value in match[2].split(',')]
    if named:
        values[-1] = re.sub(r'^and\s+', '', values[-1], flags=re.I)
        if any(not re.search(r'\S\s+\S', value) for value in values):
            return None
    unsafe = r'["“”`\r\n.!?;:]|\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except)\b'
    if (not heading or re.search(unsafe, heading, re.I) or not 2 <= len(values) <= 32
            or any(not value or len(value) > 240 or re.search(unsafe, value, re.I)
                   or bare_pipe(value) for value in values)):
        return None
    return {'heading': heading, 'named_cells' if named else 'values': values}


def prepare_row_add(request, path):
    from . import safe_routed as host
    packet = host._run_read('tables', path)
    if not valid_hash(packet):
        return None
    table = host.resolve_table_entry(host.parse_table_summary(str(packet.get('text', ''))), request['heading'])
    cells = request.get('named_cells', request.get('values', []))
    if (not table or len(table.columns) != len(cells)
            or len(set(table.columns)) != len(table.columns)):
        return None
    values = list(cells)
    if 'named_cells' in request:
        assigned = {}
        for cell in cells:
            matches = [(column, re.fullmatch(re.escape(column) + r'\s+(.+)', cell, re.I))
                       for column in table.columns]
            matches = [(column, match[1]) for column, match in matches if match]
            if len(matches) != 1 or matches[0][0] in assigned:
                return None
            column, value = matches[0]
            if not value.strip() or value != value.strip():
                return None
            assigned[column] = value
        if set(assigned) != set(table.columns):
            return None
        values = [assigned[column] for column in table.columns]
    return host.RouteSpec('table-add-row-target', path,
        host._schema('table_add_row_target',
                     'Add the complete row in the inspected column order. The host owns every cell; supply no arguments.'),
        'table-add-row', True, lambda _params: {
            'table': {'heading': table.heading, 'ordinal': table.ordinal}, 'values': values},
        'Incise resolved the complete comma-separated row against the inspected column order. '
        'Use table_add_row_target once with no arguments; the host supplies the exact cells and guarded input hash.',
        hash=packet['hash'], inspection=f'Host inspection: tables at input hash {packet["hash"]}; '
        f'one target with exactly {len(table.columns)} columns.')


def literal_cell(prompt):
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'in\s+(?:the\s+)?(.+?)\s+table,\s*(?:change|set|update)\s+(?:the\s+)?(.+?)\s+for\s+'
        r'("(?:[^"\\\r\n]|\\.)*")\s+to\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?'
        r'(?:\s+(?:keep|preserve)\s+(.+?)\s*[.!]?)?', text, re.I)
    if not match:
        return None
    table, column, preserve = title(match[1]), title(match[2]), match[5]
    if not table or not column:
        return None
    if preserve:
        if len(preserve) > 500 or re.search(r'[.!?;\r\n]', preserve) or re.search(
                r'\b(?:then|also|plus|or|ask|wait|read|inspect|verify|check|confirm|report|explain|summari[sz]e|'
                r'change|set|update|rename|remove|delete|add|insert|mark|append)\b', preserve, re.I):
            return None
        nouns = re.sub(r'\b(?:its|the|unchanged)\b', '', preserve, flags=re.I)
        if any(part.strip().strip('"').lower() == column.lower() for part in re.split(r'\s+and\s+|,', nouns, flags=re.I)):
            return None
    try:
        label, value = json.loads(match[3]), json.loads(match[4])
    except ValueError:
        return None
    if (not isinstance(label, str) or not label or re.search(r'[\r\n]', label)
            or not isinstance(value, str) or re.search(r'[\r\n]', value) or bare_pipe(value)):
        return None
    return {'table': table, 'column': column, 'label': label, 'value': value}


def literal_cells(prompt):
    """Own both assignments in a complete, unordered same-row request."""
    text = request_text(prompt)
    if text is None:
        return None
    quoted = r'("(?:[^"\\\r\n]|\\.)*")'
    match = re.fullmatch(
        r'in\s+(?:the\s+)?(.+?)(?:\s+table)?,\s*(?:change|set|update)\s+(?:the\s+)?'
        r'(.+?)\s+(?:of|for)\s+' + quoted + r'\s+to\s+' + quoted
        + r'\s+and\s+(?:its|the)\s+(.+?)\s+to\s+' + quoted + r'\s*[.!]?'
        r'(?:\s+(?:keep|preserve)\s+(?:every|all)\s+other\s+cells?(?:\s+unchanged)?\s*[.!]?)?',
        text, re.I)
    if not match:
        return None
    names = [match[index] for index in (1, 2, 5)]
    if any(not name.strip().startswith('"') and re.search(
            r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', name, re.I) for name in names):
        return None
    table, first, second = map(title, names)
    if not all((table, first, second)) or first.lower() == second.lower():
        return None
    try:
        label, value, other = [json.loads(match[index]) for index in (3, 4, 6)]
    except ValueError:
        return None
    if (not label or any(re.search(r'[\r\n]', item) for item in (label, value, other))
            or bare_pipe(value) or bare_pipe(other)):
        return None
    return {'table': table, 'label': label,
            'updates': [{'column': first, 'value': value}, {'column': second, 'value': other}]}


def literal_assignment(prompt):
    """A complete named-row assignment without an invented table address."""
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'assign\s+(.+?)\s+as\s+(?:the\s+)?(.+?)\s+for\s+(?:the\s+)?'
        r'(?P<entity>[A-Za-z][A-Za-z-]*)\s+named\s+'
        r'("(?:[^"\\\r\n]|\\.)*")\s*[.!]?'
        r'(?P<preserve>\s+keep\s+the\s+literal\s+pipe(?:\s+character)?\s+in\s+'
        r'(?:the\s+)?(?P=entity)\s+name\s*[.!]?)?', text, re.I)
    if not match:
        return _literal_named_cell(text) or _literal_entry_cell(text)
    raw_value, raw_column = match[1], match[2]
    for name in (raw_value, raw_column):
        if not name.startswith('"') and re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|as|for|named|keep|preserve)\b', name, re.I):
            return None
    column = title(raw_column)
    try:
        label = json.loads(match[4])
        value = json.loads(raw_value) if raw_value.startswith('"') else title(raw_value)
    except ValueError:
        return None
    if (not column or not label or re.search(r'[\r\n]', label)
            or not isinstance(value, str) or re.search(r'[\r\n]', value) or bare_pipe(value)):
        return None
    return {'table': None, 'column': column, 'label': label, 'value': value, 'identity': match['entity'],
            'preserve_label': match['preserve'] is not None}


def _literal_entry_cell(text):
    """An entry kind must also match the actual table heading before binding."""
    if len(text) > 16384:
        return None
    match = re.fullmatch(
        r'(?:change|set|update)\s+(?:the\s+)?(.+?)\s+of\s+(?:the\s+)?'
        r'("(?:[^"\\\r\n]|\\.)*")\s+([A-Za-z][A-Za-z-]*)\s+entry\s+to\s+(.+?)\s+'
        r'without\s+(?:altering|changing)\s+(?:its|the)\s+(?:label|name)\s+or\s+(?:any\s+)?other\s+cells\s*[.!]?', text, re.I)
    if not match:
        return None
    for raw in (match[1], match[4]):
        if not raw.startswith('"') and re.search(
                r'\b(?:if|unless|then|and|or|not|also|before|after|when|wait|ask|only|except|to|of|without|keep|preserve)\b', raw, re.I):
            return None
    column = title(match[1])
    try:
        label = json.loads(match[2])
        value = json.loads(match[4]) if match[4].startswith('"') else title(match[4])
    except ValueError:
        return None
    if (not column or not isinstance(label, str) or not label or re.search(r'[\r\n]', label)
            or not isinstance(value, str) or re.search(r'[\r\n]', value) or bare_pipe(value)):
        return None
    return {'table': None, 'column': column, 'label': label, 'value': value,
            'identity': match[3], 'preserve_label': True, 'entry_identity': True}


def _literal_named_cell(text):
    """The same complete assignment with its naming identity stated first."""
    if len(text) > 16384:
        return None
    match = re.fullmatch(
        r'for\s+(?:the\s+)?(?P<entity>[A-Za-z][A-Za-z-]*)\s+named\s+'
        r'("(?:[^"\\\r\n]|\\.)*"),\s*(?:set|change|update)\s+(?:the\s+)?(.+?)\s+to\s+(.+?)\s*[.!]?'
        r'(?P<preserve>\s+(?:keep|preserve)\s+(?:the\s+)?(?P=entity)\s+name\s+and\s+the\s+rest\s+of\s+the\s+row\s*[.!]?)?',
        text, re.I)
    if not match:
        return None
    for raw in (match[3], match[4]):
        if not raw.startswith('"') and re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except|to|keep|preserve)\b', raw, re.I):
            return None
    column = title(match[3])
    try:
        label = json.loads(match[2])
        value = json.loads(match[4]) if match[4].startswith('"') else title(match[4])
    except ValueError:
        return None
    if (not column or not isinstance(label, str) or not label or re.search(r'[\r\n]', label)
            or not isinstance(value, str) or re.search(r'[\r\n]', value) or bare_pipe(value)):
        return None
    return {'table': None, 'column': column, 'label': label, 'value': value,
            'identity': match['entity'], 'preserve_label': match['preserve'] is not None}


def literal_row_cell(prompt):
    text = request_text(prompt)
    if text is None:
        return None
    match = re.fullmatch(
        r'for\s+(?:the\s+)?(.+?)\s+row\s+in\s+(?:the\s+)?(.+?)(?:\s+table)?,\s*'
        r'replace\s+(?:its|the)\s+(.+?)\s+cell\s+with\s+("(?:[^"\\\r\n]|\\.)*")\s+'
        r'and\s+(?:retain|keep|preserve)\s+the\s+rest\s*[.!]?', text, re.I)
    if not match:
        return None
    for name in (match[1], match[2], match[3]):
        if not name.startswith('"') and re.search(r'\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b', name, re.I):
            return None
    table, column = title(match[2]), title(match[3])
    try:
        label = json.loads(match[1]) if match[1].startswith('"') else title(match[1])
        value = json.loads(match[4])
    except ValueError:
        return None
    if (not table or not column or not isinstance(label, str) or not label or re.search(r'[\r\n]', label)
            or not isinstance(value, str) or re.search(r'[\r\n]', value) or bare_pipe(value)):
        return None
    return {'table': table, 'column': column, 'label': label, 'value': value}


def literal_scoped_cell(prompt):
    """Own a complete scoped cell assignment and explicit preservation targets."""
    text = request_text(prompt)
    if text is None or len(text) > 16384:
        return None
    quoted = r'"(?:[^"\\\r\n]|\\.)*"'
    atom = r'(?:' + quoted + r'|[A-Za-z][A-Za-z0-9_-]*)'
    heading = r'(?:' + quoted + r'|[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z][A-Za-z0-9_-]*)*?)'
    match = re.fullmatch(
        r'in\s+(?:the\s+)?(?P<table>' + heading + r')(?:\s+table)?,\s*'
        r'(?:change|set|update)\s+(?:the\s+)?(?P<column>' + atom + r')\s+to\s+'
        r'(?P<value>' + atom + r')\s+for\s+(?:the\s+)?row\s+with\s+'
        r'(?P<identity>' + atom + r')\s+(?P<label>' + atom + r')\s*\.\s*'
        r'(?:preserve|keep)\s+(?:the\s+)?(?P<protected_column>' + atom + r')\s+and\s+'
        r'(?:the\s+)?(?P<protected_table>' + heading + r')\s+table(?:\s+unchanged)?\s*[.!]?',
        text, re.I)
    if not match:
        return None
    values = {}
    for name, raw in match.groupdict().items():
        if not raw.startswith('"') and re.search(
                r'\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except|keep|preserve|table)\b', raw, re.I):
            return None
        try:
            value = json.loads(raw) if raw.startswith('"') else raw.strip()
        except ValueError:
            return None
        if not value or re.search(r'[\r\n]', value):
            return None
        values[name] = value
    if bare_pipe(values['value']) or values['column'].lower() == values['protected_column'].lower():
        return None
    return {**values, 'exact_identity': True, 'preserve_label': True}


def prepare(prompt, cwd):
    from . import safe_routed as host
    addition = literal_row_add(prompt)
    request = (literal_cell(prompt) or literal_cells(prompt) or literal_assignment(prompt)
               or literal_row_cell(prompt) or literal_scoped_cell(prompt))
    found = host.extract_markdown_path(prompt)
    if not (request or addition) or not found:
        return None
    path = str((Path(cwd) / found).resolve())
    if host.safety.check_read(path):
        return None
    if addition:
        return prepare_row_add(addition, path)
    if request['table'] is None and not request.get('identity'):
        return None
    summary = host._run_read('tables', path)
    if not valid_hash(summary):
        return None
    tables = host.parse_table_summary(str(summary.get('text', '')))
    if request['table'] is not None:
        selected = host.resolve_table_entry(tables, request['table'])
        if request.get('protected_table'):
            protected = host.resolve_table_entry(tables, request['protected_table'])
            if (not selected or not protected or selected == protected
                    or sum(column.lower() == request['protected_column'].lower()
                           for column in selected.columns) != 1):
                return None
        tables = [selected] if selected else []
    updates = request.get('updates', [request])
    candidates = []
    for table in tables:
        if request.get('entry_identity') and not any(
                word in {request['identity'].lower(), request['identity'].lower() + 's'}
                for word in re.split(r'[^a-z-]+', table.heading.split('>')[-1].lower())):
            continue
        if not all(any(column.lower() == update['column'].lower() for column in table.columns)
                   for update in updates):
            continue
        packet = host._run_read('rows', path, {'table': {'heading': table.heading, 'ordinal': table.ordinal}})
        if not valid_hash(packet) or packet['hash'] != summary['hash']:
            return None
        data = packet.get('rows')
        if not isinstance(data, dict) or data.get('heading') != table.heading:
            return None
        columns, rows = data.get('columns'), data.get('rows')
        if (not isinstance(columns, list) or not columns or not all(isinstance(c, str) for c in columns)
                or len(set(columns)) != len(columns) or columns != list(table.columns)
                or not isinstance(rows, list) or data.get('total') != len(rows) or data.get('matched') != len(rows)
                or not all(isinstance(row, list) and len(row) == len(columns)
                           and all(isinstance(cell, str) for cell in row) for row in rows)):
            return None
        outputs = []
        for update in updates:
            possible = [index for index, column in enumerate(columns) if column.lower() == update['column'].lower()]
            output = columns.index(update['column']) if update['column'] in columns else possible[0] if len(possible) == 1 else None
            if output is None or output in outputs:
                return None
            outputs.append(output)
        def matches_label(cell):
            return cell == request['label'] or ('\\' not in request['label'] and '|' in request['label']
                                               and cell.replace('\\|', '|') == request['label'])
        identity = None
        if request.get('identity'):
            named = [index for index, column in enumerate(columns)
                     if column.lower() == request['identity'].lower()
                     or (not request.get('exact_identity') and column.lower() in {'name', 'title', 'label'})
                     or (request.get('entry_identity') and (column.lower() in {'asset', 'item'}
                         or column.lower() == request['identity'].lower() + ' name'))]
            if len(named) != 1:
                possible = named if named else list(range(len(columns)))
                if any(matches_label(row[index]) for row in rows for index in possible):
                    return None
                continue
            identity = named[0]
        for row in rows:
            for key, cell in enumerate(row):
                if identity is not None and key != identity:
                    continue
                if matches_label(cell):
                    if request.get('preserve_label') and key in outputs and row[key] != request['value']:
                        return None
                    candidates.append((table, packet, columns, outputs, row, key))
    if len(candidates) != 1:
        return None
    table, packet, columns, outputs, row, key = candidates[0]
    if 'updates' in request:
        # "And" supplies no execution order. Keep the inspected identity stable
        # until the last operation, even when the user also changes that cell.
        # Neither replacement text nor a guessed post-write selector is repaired.
        ordered = sorted(zip(outputs, updates), key=lambda item: item[0] == key)
        operations = [{'operation': 'table-update-cell', 'arguments': {
            'table': {'heading': table.heading, 'ordinal': table.ordinal},
            'where': {columns[key]: row[key]}, 'column': columns[index], 'value': update['value']}}
            for index, update in ordered]
        return host.RouteSpec('literal-compound', path,
            host._schema('literal_compound_target', 'Complete the entire literal request; the host owns the ordered operations and every argument. Supply no arguments.'),
            operations[0]['operation'], True, lambda _params: dict(operations[0]['arguments']),
            'Incise resolved both cell assignments through tables and unfiltered rows at one input hash. Use literal_compound_target once with no arguments. The host applies both updates to the exact stored row selector, changing its identity last if requested. Both operations use guarded hashes and the existing compound rollback.',
            hash=packet['hash'], followups=lambda _params: operations[1:],
            inspection=f'Host inspection: tables and rows agree at input hash {packet["hash"]}; unique row and both distinct output columns resolved.')
    output = outputs[0]
    arguments = {'table': {'heading': table.heading, 'ordinal': table.ordinal},
                 'where': {columns[key]: row[key]}, 'column': columns[output], 'value': request['value']}
    return host.RouteSpec('table-update-cell-target', path,
        host._schema('table_update_cell_target', 'Apply the complete literal cell update. Stored selectors come from the actual reader; supply no arguments.'),
        'table-update-cell', True, lambda _params: dict(arguments),
        "Incise resolved the complete cell request through tables and unfiltered rows at one input hash. Use table_update_cell_target once with no arguments. The host copies the exact stored-source selector and preserves the user's replacement value without escaping it.",
        hash=packet['hash'], inspection=f"Host inspection: tables and rows agree at input hash {packet['hash']}; unique row and output column resolved.")
