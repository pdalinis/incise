"""Exact Mellum profile guidance and argument remedies, without Markdown parsing."""
import re
import json

GUIDANCE = (
    "Use Incise for structured Markdown edits and finish every requested step. "
    "Preparing a binding does not execute it. Invoke the advertised tool before reporting an edit. "
    "The host inspects structural addresses before edits and checks the resulting hash; "
    "host receipts are not model-issued reader calls. A structural check does not prove task completion. "
    "For child sections explicitly use first-child or last-child relative to the existing parent; "
    "before and after create siblings. Deleting a section and its descendants requires subtree=true. "
    "Preserve literal text and JSON value types. Wait when approval is required. "
    "Do not infer list renumbering, previous values, or parent-child relationships from the request. "
    "For local tools, send one entry in tool_call.calls per invocation. "
    "Use separate invocations for multiple steps. A refused call did not perform its requested edit; "
    "correct the call and finish remaining steps before claiming completion."
)

REPORT_GUIDANCE = (
    "Report only actual result descriptions and literal checker status. "
    "A verification with verified=true and a matching report hash establishes that structural check. "
    "Use its actual report.status and finding count; info is not clean. "
    "Omit locations, previous values and other details not established by the result."
)


def execution_tool_choice(schema, tool_names, discovery):
    """Require only an executable, completely host-bound function."""
    parameters = schema.get('parameters', {})
    if (parameters.get('type') != 'object' or parameters.get('properties') != {}
            or parameters.get('additionalProperties') is not False
            or parameters.get('required', []) != []):
        return None
    name = 'tool_call' if discovery else schema.get('name')
    if not isinstance(name, str) or name not in tool_names:
        return None
    return {'type': 'function', 'function': {'name': name}}


def completion_receipt(value):
    verification = value.get('verification')
    if not isinstance(verification, dict):
        return None
    report = verification.get('report')
    if (verification.get('verified') is not True or not isinstance(report, dict)
            or report.get('schema_version') != 1 or report.get('hash') != value.get('hash')
            or report.get('status') not in {'clean', 'info', 'warning', 'error'}
            or not isinstance(report.get('findings'), list)
            or not isinstance(value.get('description'), str) or not value['description'].strip()
            or not isinstance(value.get('path'), str)):
        return None
    return {'description': value['description'], 'path': value['path'], 'hash': report['hash'],
            'check_status': report['status'], 'finding_count': len(report['findings'])}


def scope_discovery(result, allowed, owned):
    """Omit inactive Incise placeholders while preserving other native tools."""
    try:
        value = json.loads(result) if isinstance(result, str) else result
    except (ValueError, TypeError):
        return result
    if not isinstance(value, dict) or not isinstance(value.get('tools'), dict):
        return result
    removed = set(value['tools']) & (owned - allowed)
    if not removed:
        return result
    value = {**value, 'tools': {name: tool for name, tool in value['tools'].items() if name not in removed}}
    if isinstance(value.get('results'), list):
        value['results'] = [{**group, 'matches': [name for name in group['matches'] if name not in removed]}
                            if isinstance(group, dict) and isinstance(group.get('matches'), list) else group
                            for group in value['results']]
    # The host count covers its global registry, including inactive placeholders.
    # Give the exact request scope rather than relabeling that global count.
    value.pop('total_available', None)
    value['incise_scope'] = {'active_tools': sorted(allowed), 'inactive_tools_omitted': sorted(removed)}
    return json.dumps(value, ensure_ascii=False) if isinstance(result, str) else value


def scope_catalogue(tools, allowed, owned):
    """Scope the installed Hermes Incise catalogue, preserving native schemas."""
    result = []
    for tool in tools:
        function = tool.get('function', tool) if isinstance(tool, dict) else {}
        if not isinstance(function, dict):
            result.append(tool)
            continue
        description = function.get('description')
        if function.get('name') != 'tool_search' or not isinstance(description, str):
            result.append(tool)
            continue
        group = re.search(r'(?m)^incise tools \((\d+)\):\n((?:- [^\n]+(?:\n|$))+)', description)
        if group is None:
            result.append(tool)
            continue
        lines = group[2].splitlines(keepends=True)
        names = [re.match(r'- ([A-Za-z_][A-Za-z0-9_]*): ', line) for line in lines]
        if (not all(names) or len(lines) != int(group[1])
                or len({match[1] for match in names}) != len(lines)):
            result.append(tool)
            continue
        retained = [line for line, match in zip(lines, names) if match[1] not in owned - allowed]
        removed = len(lines) - len(retained)
        if not removed:
            result.append(tool)
            continue
        scoped = description[:group.start()] + f'incise tools ({len(retained)}):\n' + ''.join(retained) + description[group.end():]
        total = re.match(r'Search (\d+) additional tools\b', scoped)
        if total and int(total[1]) >= removed:
            scoped = scoped[:total.start(1)] + str(int(total[1]) - removed) + scoped[total.end(1):]
        updated = {**function, 'description': scoped}
        result.append({**tool, 'function': updated} if 'function' in tool else updated)
    return result


def instructions(prompt):
    value = re.sub(r"```[\s\S]*?```|~~~[\s\S]*?~~~", " ", prompt)
    value = re.sub(r'`[^`\n]*`|"[^"\n]*"|“[^”\n]*”', " ", value)
    return re.sub(r"(^|[\s(\[:])'[^'\n]*'(?=$|[\s)\],.!?:;])", " ", value)


def needs_continuation(prompt):
    text = instructions(prompt)
    parts = re.split(r'(?:[.!?;]\s+|\r?\n[ \t]*\r?\n)', text)
    commands = [part for part in parts if re.match(
        r'^(?:add|append|insert|remove|delete|update|change|set|mark|rename|replace|promote|demote|clear|fill|create|make|ensure|confirm|read|inspect|verify|check|show|display|print|explain|summari[sz]e)\b',
        re.sub(r'^in\b[^:,\n]*[:,]\s*', '', part.strip(), flags=re.I), re.I)]
    if len(commands) > 1:
        return True
    return bool(re.search(r"\b(?:then|also|afterwards?|finally|both)\b", text, re.I) or re.search(
        r"\b(?:and|plus)\s+(?:also\s+)?(?:add|append|insert|remove|delete|update|change|set|mark|rename|replace|promote|demote|clear|fill|create|read|inspect|verify|check|show|display|print|explain|summari[sz]e|compare|count|calculate|tell|report|find|search)\b",
        text, re.I))


def argument_remedy(prompt, tool_name, args):
    from . import mellum_typed
    typed = mellum_typed.argument_remedy(prompt, tool_name, args)
    if typed:
        return typed
    if tool_name in {"edit", "patch", "write", "write_file"} and isinstance(args, dict):
        path = args.get("path") or args.get("file_path")
        if isinstance(path, str) and re.search(r"\.(?:md|markdown)$", path, re.I):
            text = instructions(prompt)
            for action in re.finditer(r"\b(?:replace|rewrite|overwrite|clear|empty)\b", text, re.I):
                if re.search(r"\b(?:do\s+not|don't|never)\s*$", text[:action.start()], re.I):
                    continue
                clause = re.split(r"[.!?;\n]", text[action.end():], maxsplit=1)[0]
                if (re.search(r"\b(?:body|contents?)\b.*\b(?:under|beneath|section|heading)\b", clause, re.I)
                        or re.search(r"\b(?:section|heading)\b.*\b(?:body|contents?)\b", clause, re.I)):
                    return ("This request replaces a section body. Use md_outline and section_edit action replace-body "
                            "with overwrite=true for a nonempty body. The semantic operation preserves descendants. "
                            "A generic paragraph edit does not perform this request through the required structured interface. "
                            "This call was not executed.")
    if tool_name != "section_edit" or not isinstance(args, dict):
        return None
    if args.get('action') == 'append' and isinstance(args.get('text'), str):
        payload = re.sub(r'```[\s\S]*?```|~~~[\s\S]*?~~~', ' ', args['text'])
        text = instructions(prompt)
        if (re.search(r'^[ \t]*(?:[-+*]|\d+[.)])\s+\[[ xX]\](?:\s|$)', payload, re.M)
                and (re.search(r'\b(?:check|uncheck|complete|finish|tick|untick)\b', text, re.I)
                     or re.search(r'\b(?:mark|set|make|change|clear)\b[^.!?;\r\n]*\b(?:done|complete|completed|pending|checked|unchecked|checkmark|checkbox)\b', text, re.I))):
            return ("A section append cannot change an existing task checkbox; it creates a separate item and may lose its nesting. "
                    "Inspect with md_lists and list_get, then use list_edit action set-checked with the existing item's exact match "
                    "and requested checked boolean. This call was not executed.")
    from . import mellum_table
    if mellum_table.literal_row_add(prompt):
        return ("This request adds a row to an existing table. Use md_tables then table_edit action add-row "
                "with one value per inspected column. A section append separates the new line from the table "
                "and does not add a table row. This call was not executed.")
    from . import mellum_literal_plan
    task = mellum_literal_plan.atomic_literal(prompt)
    if task and task.get('kind') == 'add-task' and 'checked' in task:
        return ("This request appends a task to an existing list. Use md_lists then list_edit action add-item "
                "with the requested checked state. A section append inserts section-body spacing and is not "
                "this list operation. This call was not executed.")
    text = instructions(prompt)
    if (args.get("action") == "replace-body" and re.search(r"\b(?:add|insert|append|remove|delete|mark)\b", text, re.I)
            and not re.search(r"\b(?:replace|rewrite|overwrite|revise)\b", text, re.I)):
        return ("This request adds or removes content; replacing the section body would rewrite unrelated structure. "
                "Use md_lists and list_edit for list items, md_tables and table_edit for table changes, "
                "or section_edit append/insert for an explicitly requested section change. This call was not executed.")
    child = re.search(r"\b(?:create|add|insert)\s+(?:(?:a|an|the|new|final|first|last|nested)\s+)*(?:child\s+(?:section|heading)|subsection)\b", text, re.I)
    if child and args.get("action") == "insert" and "position" not in args:
        return ("Creating a child section requires section_edit action insert with explicit first-child or last-child "
                "position, the existing parent in section.heading, the new name in new_heading and its text in body. "
                "Before/after create siblings; append changes an existing body. This call was not executed.")
    return None


def readonly_guidance(prompt, policy):
    """Human display guidance only; never normalize mutation arguments."""
    if policy is None or policy.kind not in {'read-only', 'inspection'}:
        return None
    if re.search(r'\b(?:raw|verbatim|source|markdown|json|yaml|code|exact)\b', instructions(prompt), re.I):
        return None
    if '```' in prompt or '~~~' in prompt:
        return None
    for label in re.finditer(r'''(?P<quote>[`"'])(?:raw|verbatim|source|markdown|json|yaml|code|exact)(?P=quote)''', prompt, re.I):
        from .request_policy import instruction_text
        prefix = instruction_text(prompt)[:label.start()]
        if re.search(r'\b(?:return|respond|answer|format|output|print|show|give|use|using|as|in)\b[^.!?\r\n]{0,80}$', prefix, re.I):
            return None
    return (
        "For this read-only answer in ordinary prose, interpret JSON string escaping in a tool response "
        "as transport encoding and answer from the decoded text. Do not echo extra JSON backslashes. "
        "A Markdown table source cell containing `a \\| b` has the human-readable label `a | b`; "
        "render that label with a literal pipe in final prose. This display rule never changes tool "
        "arguments: selectors and replacement values remain stored Markdown source with their actual "
        "escapes. Answer only the requested facts; omit unrequested raw-source representations."
    )
