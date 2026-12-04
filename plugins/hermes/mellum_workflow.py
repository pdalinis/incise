"""Exact Mellum profile guidance and argument remedies, without Markdown parsing."""
import re

GUIDANCE = (
    "Use Incise for structured Markdown edits and finish every requested step. "
    "The host inspects structural addresses before edits and checks the resulting hash; "
    "host receipts are not model-issued reader calls. A structural check does not prove task completion. "
    "For child sections explicitly use first-child or last-child relative to the existing parent; "
    "before and after create siblings. Deleting a section and its descendants requires subtree=true. "
    "Preserve literal text and JSON value types. Wait when approval is required. "
    "After completion, give a short report using only actual result descriptions and literal checker status. "
    "Do not infer list renumbering, previous values, or parent-child relationships from the request. "
    "If verification is missing or false, say validation was not established."
)


def instructions(prompt):
    value = re.sub(r"```[\s\S]*?```|~~~[\s\S]*?~~~", " ", prompt)
    value = re.sub(r'`[^`\n]*`|"[^"\n]*"|“[^”\n]*”', " ", value)
    return re.sub(r"(^|[\s(\[:])'[^'\n]*'(?=$|[\s)\],.!?:;])", " ", value)


def needs_continuation(prompt):
    text = instructions(prompt)
    return bool(re.search(r"\b(?:then|also|afterwards?|finally|both)\b", text, re.I) or re.search(
        r"\b(?:and|plus)\s+(?:also\s+)?(?:add|append|insert|remove|delete|update|change|set|mark|rename|replace|promote|demote|clear|fill|create|read|inspect|verify|check|show|display|print|explain|summari[sz]e|compare|count|calculate|tell|report|find|search)\b",
        text, re.I))


def argument_remedy(prompt, tool_name, args):
    if tool_name != "section_edit" or not isinstance(args, dict):
        return None
    text = instructions(prompt)
    if (args.get("action") == "replace-body" and re.search(r"\b(?:add|insert|append|remove|delete|mark)\b", text, re.I)
            and not re.search(r"\b(?:replace|rewrite|overwrite|revise)\b", text, re.I)):
        return ("This request adds or removes content; replacing the section body would rewrite unrelated structure. "
                "Use md_lists and list_edit for list items, md_tables and table_edit for table changes, "
                "or section_edit append/insert for an explicitly requested section change. This call was not executed.")
    child = re.search(r"\b(?:create|add|insert)\s+(?:(?:a|an|the|new|final|first|last|nested)\s+)*(?:child\s+(?:section|heading)|subsection)\b", text, re.I)
    if child and ((args.get("action") == "insert" and "position" not in args) or args.get("action") == "append"):
        return ("Creating a child section requires section_edit action insert with explicit first-child or last-child "
                "position, the existing parent in section.heading, the new name in new_heading and its text in body. "
                "Before/after create siblings; append changes an existing body. This call was not executed.")
    return None
