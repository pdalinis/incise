"""Conservative prerequisites for the explicit SenseNova Hermes composition."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Optional, Tuple


@dataclass(frozen=True)
class RequestPolicy:
    context: str
    heading_condition: Optional[Tuple[str, bool]] = None
    list_inspection: Optional[Tuple[str, bool]] = None
    exactly_once: Optional[str] = None
    reply_only: bool = False
    has_remaining_steps: bool = False
    kind: str = "condition"


def allows_tool(tool_name, arguments):
    """Known inspection capabilities only while a request policy blocks writes."""
    if not isinstance(tool_name, str):
        return False
    if tool_name in {'read_file', 'search_files', 'skills_list', 'skill_view',
                     'tool_search', 'tool_describe', 'table_get', 'table_query',
                     'frontmatter_get', 'list_get', 'section_get',
                     'md_tables', 'md_lists', 'md_outline', 'md_check'}:
        return True
    if not isinstance(arguments, dict):
        return False
    if tool_name == 'tool_call':
        calls = arguments.get('calls')
        return (set(arguments) == {'calls'} and isinstance(calls, list) and bool(calls)
                and all(isinstance(call, dict) and set(call) <= {'name', 'arguments'}
                        and call.get('name') != 'tool_call'
                        and allows_tool(call.get('name'), call.get('arguments')) for call in calls))
    if tool_name == 'process_manage':
        action = arguments.get('action')
        return (set(arguments) <= {'action', 'session_id', 'timeout', 'offset', 'limit'}
                and isinstance(action, str) and action in {'list', 'poll', 'log', 'wait'})
    if tool_name != 'terminal' or not isinstance(arguments.get('command'), str):
        return False
    if not set(arguments) <= {'command', 'timeout', 'workdir'}:
        return False
    if 'workdir' in arguments and not isinstance(arguments['workdir'], str):
        return False
    # Opaque shell/program execution is not an inspection capability. Native
    # read tools cover other inspections without guessing shell side effects.
    return re.fullmatch(r'''(?:pwd(?:[ \t]+-[LP])?|ls(?:[ \t]+(?:[A-Za-z0-9_./-]+|"[A-Za-z0-9_./ -]+"|'[A-Za-z0-9_./ -]+'))*)''',
                        arguments['command'].strip()) is not None


def instruction_text(prompt: str) -> str:
    # Preserve positions while masking literal payloads. Words inside a requested
    # item/heading/code block must not become instructions to the host.
    instructions = re.sub(r"```[\s\S]*?```|~~~[\s\S]*?~~~", lambda m: " " * len(m[0]), prompt)
    instructions = re.sub(r'`[^`\n]*`|"[^"\n]*"|“[^”\n]*”', lambda m: " " * len(m[0]), instructions)
    instructions = re.sub(r"(^|[\s(\[:])'[^'\n]*'(?=$|[\s)\],.!?:;])",
                          lambda m: " " * len(m[0]), instructions)
    return instructions


def continuation_required(prompt: str, *, write: bool) -> bool:
    instructions = instruction_text(prompt)
    if re.search(r"\b(?:verify|compare|search|explain|look\s+up)\b", instructions, re.I):
        return True
    reads = list(re.finditer(r"\b(?:read|inspect)\b", instructions, re.I))
    return bool(reads) if write else len(reads) > 1 or bool(re.search(
        r"\b(?:then|also|afterwards)\b[^.!?\n]*\b(?:read|inspect|check)\b", instructions, re.I))


def classify(prompt: str, *, possessive_approval: bool = False) -> Optional[RequestPolicy]:
    instructions = instruction_text(prompt)
    remaining = bool(re.search(r"\b(?:read|inspect|verify|compare|search|explain|look\s+up)\b", instructions, re.I))
    permission = re.sub(
        r"\b(?:do\s+not|don't|never)\s+(?:ask|wait)\b[^.!?\n]*|"
        r"\b(?:no\s+need|you\s+(?:do\s+not|don't)\s+need|you\s+need\s+not)\s+to\s+(?:ask|wait)\b[^.!?\n]*",
        " ", instructions, flags=re.I)
    approval_noun = r"(?:my\s+)?(?:approval|confirmation)" if possessive_approval else r"(?:approval|confirmation)"
    approval = (
        r"\bask(?:\s+me)?\s+(?:for\s+)?" + approval_noun + r"\b|"
        r"\b(?:confirm|check)\s+with\s+me\s+before\b|"
        r"\bwait\s+(?:until|for)\b[^.!?\n]{0,80}\b(?:approve|approval|confirm|confirmation)\b|"
        r"\b(?:do\s+not|don't|must\s+not)\s+(?:edit|change|add|insert|remove|delete|modify)\b"
        r"[^.!?\n]{0,100}\buntil\b[^.!?\n]{0,60}\b(?:approve|confirm)\b")
    if re.search(approval, permission, re.I):
        return RequestPolicy("Approval is pending. No edit has been performed. Ask the user: "
                             "May I proceed with the requested edit? Then wait for their approval before editing. "
                             "Do not suggest system configuration changes are needed to grant approval.",
                             reply_only=not remaining, has_remaining_steps=remaining, kind="approval")
    if re.search(r"\b(?:ask(?:\s+me)?\s+(?:which|to\s+clarify)|do\s+not\s+guess|don't\s+guess)\b", instructions, re.I):
        return RequestPolicy("The user requires clarification. Ask which target they mean, then wait. "
                             "Do not guess or claim an edit.", reply_only=not remaining,
                             has_remaining_steps=remaining, kind="clarification")
    target = re.search(r'\b(loose|tight)\s+list\s+under\s+["“]([^"”\n]+)["”]', prompt, re.I)
    inspection = ((target[2], target[1].lower() == "loose")
                  if target and instructions[target.start()].isalpha() else None)
    no_edit = (
        r"\b(?:do\s+not|don't|must\s+not|never)\s+(?:edit|modify|change|alter)\s+"
        r"(?:the\s+file|(?:(?:any|the|these|all)\s+)?files|this\s+(?:file|document)|anything)\s*(?:[.!?;]|$)|"
        r"\b(?:do\s+not|don't)\s+add,?\s*remove\s+or\s+change\s+anything\s*(?:[.!?;]|$)|"
        r"\b(?:do\s+not|don't)\s+(?:edit|modify|change)\s+(?:yet|for\s+now)\b")
    if re.search(no_edit, instructions, re.I):
        simple_inspection = bool(re.search(r"\b(?:item\s+texts|how\s+many\s+items|count\s+(?:the\s+)?items)\b", instructions, re.I))
        extra = bool(re.search(r"\b(?:also|then|afterwards|compare|verify|search|explain|read)\b", instructions, re.I))
        return RequestPolicy("The user requested inspection without editing. Answer from the inspected snapshot. "
                             "Do not perform or claim an edit. Incise mutations are blocked for this request.",
                             list_inspection=inspection, has_remaining_steps=extra,
                             kind="inspection" if simple_inspection else "read-only")
    if re.search(r"\bfirst\s+read\s+the\s+entire\s+(?:current\s+)?file\b", instructions, re.I):
        return RequestPolicy("The user's explicitly requested full-file-read prerequisite has not been performed. "
                             "Reply briefly that no full-file read or edit was performed and a supported read-first "
                             "workflow is needed for this request. This is a limitation of the requested sequence, "
                             "not a claim that ordinary Incise edits require raw file contents. Do not invent "
                             "indentation, file-permission, or implementation explanations.",
                             reply_only=True, kind="capability")
    conditions = list(re.finditer(r"\b(?:if|unless|until|provided|only\s+when)\b", instructions, re.I))
    if conditions:
        predicate = None
        pattern = r'\b(?:only\s+proceed\s+)?if\s+(?:a|the)\s+heading\s+(?:named\s+)?["“]([^"”\n]+)["”]\s+exists(?:\s+in\s+(?:`[^`\n]+\.md`|[^\s,;`"\x27<>]+\.md))?\s*([,;.])'
        for match in re.finditer(pattern, prompt, re.I):
            if len(conditions) == 1 and conditions[0].start() == match.start() + match[0].lower().index("if"):
                predicate = (match[1], match[2] == ",")
                break
        once = re.search(r'\bcontains\s+exactly\s+one\s+item\s+["“]([^"”\n]+)["”]', prompt, re.I)
        membership = (len(conditions) == 1 and once and inspection and re.search(
            r"\bif\s+it\s+is\s+already\s+present\s+once,\s*leave\s+the\s+file\s+unchanged\s*[.!]?$",
            prompt.strip(), re.I))
        return RequestPolicy("The request has a prerequisite. Incise mutations are blocked in this guarded "
                             "workflow; do not perform or claim an edit. Inspect only as needed. If recorded "
                             "results already answer whether the requested condition holds, briefly report that outcome "
                             "and that the file was left unchanged, then stop. Otherwise report what remains "
                             "unverified. Do not add unrequested search settings, unrelated matches or "
                             "tool-choice explanations; do not invent a check.",
                             heading_condition=predicate, list_inspection=inspection,
                             exactly_once=once[1] if membership else None, has_remaining_steps=remaining)
    return None
