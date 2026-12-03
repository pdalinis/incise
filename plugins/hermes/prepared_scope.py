"""Pure whole-request proof for optional native-derived prepared reports.

The route owns address resolution and prerequisites at its inspected input hash.
This module proves only that the entire request is one supported action and that
its literals and target agree with those resolved arguments. It performs no IO,
executes no edit, and never converts requested values into observed outcomes.
"""
from __future__ import annotations

import re

# kind: (operation, provider tool)
SECTIONS = {
    'section-rename': ('section-rename', 'section_rename_target'),
    'section-replace-body': ('section-replace-body', 'section_replace_target'),
    'section-append': ('section-append', 'section_append_target'),
    'section-delete-target': ('section-delete', 'section_delete_target'),
    'section-insert': ('section-insert', 'section_insert_target'),
}
TABLES = {'table-add-row-target': ('table-add-row', 'table_add_row_target')}
OPERATIONS = {**SECTIONS, **TABLES}


def _quoted(name):
    return (rf'(?:"(?P<{name}_straight>[^"\r\n]+)"|'
            rf'“(?P<{name}_curly>[^”\r\n]+)”|`(?P<{name}_code>[^`\r\n]+)`)')


def _value(match, name):
    return next((match.groupdict().get(name + '_' + style)
                 for style in ('straight', 'curly', 'code')
                 if match.groupdict().get(name + '_' + style) is not None), None)


def _match(pattern, request):
    return re.fullmatch(pattern + r'\s*[.!]?', request.strip(), re.I)


def _target(resolved, requested):
    if not isinstance(resolved, str) or not isinstance(requested, str):
        return False
    actual = [part.strip() for part in resolved.split('>')]
    wanted = [part.strip() for part in requested.split('>')]
    return bool(wanted) and all(wanted) and len(actual) >= len(wanted) and actual[-len(wanted):] == wanted


def prepared_request(kind, request, arguments):
    if kind == 'table-add-row-target':
        return _table_add(request, arguments)
    return section_request(kind, request, arguments)


def _table_add(request, arguments):
    """Match a complete row addition without treating inputs as readback."""
    if not isinstance(request, str) or not isinstance(arguments, dict) or set(arguments) != {'table', 'values'}:
        return False
    table = arguments['table']
    if (not isinstance(table, dict) or set(table) != {'heading', 'ordinal'}
            or not isinstance(table['heading'], str) or type(table['ordinal']) is not int
            or table['ordinal'] < 0):
        return False
    named = _match(
        r'add\s+a\s+row\s+(?:to|at\s+the\s+end\s+of)\s+the\s+(?P<target>[^\r\n]+?)'
        r'\s+table\s+for\s+a\s+component\s+named\s+' + _quoted('component')
        + r'\s+with\s+status\s+' + _quoted('status') + r'\s+and\s+owner\s+' + _quoted('owner')
        + r'(?:\.?\s+put\s+it\s+at\s+the\s+end\s+of\s+the\s+table)?', request)
    if named:
        values = arguments['values']
        if (not isinstance(values, dict) or len(values) != 3
                or any(not isinstance(key, str) or not isinstance(value, str)
                       for key, value in values.items())):
            return False
        folded = {key.casefold(): value for key, value in values.items()}
        return (_target(table['heading'], named['target'].strip())
                and folded == {key: _value(named, key) for key in ('component', 'status', 'owner')})
    ordered = _match(r'add\s+a\s+row\s+with\s+the\s+values\s+(?P<values>[^\r\n]+?)'
                     r'\s+to\s+the\s+table\s+under\s+' + _quoted('target'), request)
    if not ordered or not isinstance(arguments['values'], list):
        return False
    values = [value.strip() for value in re.split(r'\s*,\s*|\s+and\s+', ordered['values']) if value.strip()]
    return (len(values) >= 2 and all(re.fullmatch(r'[^\s,"“”]+', value) for value in values)
            and _target(table['heading'], _value(ordered, 'target'))
            and arguments['values'] == values)


def section_request(kind, request, arguments):
    """Fail closed on unknown grammar, extra work, or mismatched native inputs."""
    if not isinstance(request, str) or not isinstance(arguments, dict):
        return False
    target = arguments.get('section')
    if kind == 'section-rename' and set(arguments) == {'section', 'heading'}:
        m = _match(r'rename(?:\s+the)?\s+' + _quoted('target')
                   + r'\s+(?:heading\s+)?to\s+' + _quoted('heading'), request)
        return bool(m and _target(target, _value(m, 'target'))
                    and arguments['heading'] == _value(m, 'heading'))
    if kind == 'section-replace-body' and set(arguments) == {'section', 'text', 'overwrite'}:
        if arguments['overwrite'] is not True:
            return False
        m = _match(r'replace\s+the\s+introductory\s+paragraph\s+under\s+(?P<target>[^\r\n]+?)'
                   r'\s+(?:--|—)\s+the\s+one\s+before\s+the\s+(?P<child>[^\r\n]+?)'
                   r'\s+subsection\s+(?:--|—)\s+with\s+' + _quoted('body'), request)
        if m:
            # The existing route verifies the named direct child at its input
            # hash. The report labels these arguments as input, not a readback.
            return (_target(target, m['target']) and bool(m['child'].strip())
                    and arguments['text'] == _value(m, 'body'))
        m = _match(r'replace\s+(?:the\s+)?(?:text|body|content)\s+under\s+'
                   r'(?P<target>[^\r\n]+?)\s+with\s+' + _quoted('body'), request)
        return bool(m and _target(target, m['target']) and arguments['text'] == _value(m, 'body'))
    if kind == 'section-delete-target' and set(arguments) == {'section', 'subtree'}:
        m = _match(r'delete\s+the\s+(?P<child>[^\r\n]+?)\s+section\s+under\s+'
                   r'(?P<parent>[^\r\n,]+?),\s*including\s+everything\s+in\s+it', request)
        return bool(m and arguments['subtree'] is True
                    and _target(target, m['parent'].strip() + ' > ' + m['child'].strip()))
    if kind == 'section-append' and set(arguments) == {'section', 'text'}:
        return _append(request, target, arguments['text'])
    if kind == 'section-insert':
        return _insert(request, arguments)
    return False


def _append(request, target, text):
    m = _match(r'add\s+a\s+sentence\s+to\s+the\s+(?P<release>\[[^\]\r\n]+\])'
               r'\s+release\s+itself\s+(?:--|—)\s+not\s+to\s+any\s+of\s+its'
               r'\s+subsections\s+(?:--|—)\s+saying\s+' + _quoted('text'), request)
    if m:
        # The route already resolves a unique dated release heading.
        leaf = target.rsplit(' > ', 1)[-1] if isinstance(target, str) else ''
        return leaf.startswith(m['release'] + ' ') and text == _value(m, 'text')
    m = _match(r'add\s+the\s+line\s+' + _quoted('text')
               + r'\s+to\s+the\s+(?P<index>first|second|third)\s+of\s+the'
               r'\s+(?P<count>two|three)\s+(?P<target>[^\r\n]+?)\s+sections', request)
    if m:
        indexes = {'first': 0, 'second': 1, 'third': 2}
        counts = {'two': 2, 'three': 3}
        index = indexes[m['index'].lower()]
        return (isinstance(target, dict) and set(target) == {'path', 'ordinal'}
                and type(target['ordinal']) is int and target['ordinal'] == index
                and index < counts[m['count'].lower()] and target['path'] == m['target'].strip()
                and text == _value(m, 'text'))
    patterns = [
        r'add\s+a\s+sentence\s+to\s+the\s+' + _quoted('target')
        + r'\s+section\s+saying\s+' + _quoted('text'),
        r'add\s+the\s+sentence\s+' + _quoted('text') + r'\s+to\s+the\s+'
        + _quoted('target') + r'\s+section',
    ]
    for pattern in patterns:
        m = _match(pattern, request)
        if m:
            return _target(target, _value(m, 'target')) and text == _value(m, 'text')
    m = _match(r'add\s+' + _quoted('text') + r'\s+to\s+the\s+(?P<child>[^\r\n]+?)'
               r'\s+section\s+under\s+(?P<parent>[^\r\n]+?)', request)
    return bool(m and _target(target, m['parent'].strip() + ' > ' + m['child'].strip())
                and text == _value(m, 'text'))


def _insert(request, arguments):
    m = _match(r'under\s+(?:the\s+)?(?P<parent>[^\r\n,]+?)\s+section,\s*add\s+(?:an?|the)'
               r'\s+(?P<heading>[^\r\n,]+?)\s+section,\s*and\s+give\s+it\s+(?:an?|the)'
               r'\s+(?P<child>[^\r\n]+?)\s+subsection\s+saying\s+' + _quoted('body'), request)
    if m:
        return (set(arguments) == {'section', 'position', 'heading', 'children'}
                and _target(arguments['section'], m['parent'])
                and arguments['position'] == 'last-child'
                and arguments['heading'] == m['heading'].strip()
                and arguments['children'] == [{'heading': m['child'].strip(), 'body': _value(m, 'body')}])
    m = _match(r'at\s+the\s+end\s+of\s+(?P<parent>[^\r\n,]+),\s*add\s+(?:an?|the)'
               r'\s+(?P<heading>[^\r\n,]+?)\s+section\s+with\s+two\s+subsections:\s*'
               r'(?P<first>[^\r\n,]+?),\s*saying\s+' + _quoted('first_body')
               + r',\s*and\s+(?P<second>[^\r\n,]+?),\s*saying\s+' + _quoted('second_body'), request)
    if m:
        return (set(arguments) == {'section', 'position', 'heading', 'children'}
                and _target(arguments['section'], m['parent'])
                and arguments['position'] == 'last-child'
                and arguments['heading'] == m['heading'].strip()
                and arguments['children'] == [
                    {'heading': m['first'].strip(), 'body': _value(m, 'first_body')},
                    {'heading': m['second'].strip(), 'body': _value(m, 'second_body')}])
    m = _match(r'under\s+(?:the\s+)?(?P<parent>[^\r\n,]+),\s*add\s+(?:an?|the)'
               r'\s+(?P<heading>[^\r\n]+?)\s+subsection\s+after\s+the\s+existing\s+ones,'
               r'\s*saying\s+' + _quoted('body'), request)
    if m:
        return (set(arguments) == {'section', 'position', 'heading', 'body'}
                and _target(arguments['section'], m['parent'])
                and arguments['position'] == 'last-child'
                and arguments['heading'] == m['heading'].strip()
                and arguments['body'] == _value(m, 'body'))
    m = _match(r'add\s+a\s+new\s+release\s+section\s+for\s+version\s+'
               r'(?P<version>[0-9A-Za-z.+-]+),\s*dated\s+(?P<date>\d{4}-\d{2}-\d{2}),'
               r'\s*immediately\s+(?:above|before)\s+the\s+(?P<release>\[[^\]\r\n]+\])'
               r'\s+release\.\s+give\s+it\s+(?:an?|the)\s+(?P<heading>[^\r\n]+?)'
               r'\s+subsection\s+containing\s+the\s+line\s+' + _quoted('body'), request)
    if not m:
        return False
    target = arguments.get('section')
    leaf = target.rsplit(' > ', 1)[-1] if isinstance(target, str) else ''
    return (set(arguments) == {'section', 'position', 'heading', 'children'}
            and leaf.startswith(m['release'] + ' ') and arguments['position'] == 'before'
            and arguments['heading'] == '[' + m['version'] + '] - ' + m['date']
            and arguments['children'] == [{'heading': m['heading'].strip(), 'body': _value(m, 'body')}])
