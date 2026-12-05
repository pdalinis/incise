"""Context-local opt-in to JSON-typed metadata assignment for exact Mellum."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import re

_ACTIVE = ContextVar("incise_mellum_typed_metadata", default=False)


@contextmanager
def typed_metadata(enabled):
    token = _ACTIVE.set(bool(enabled))
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def core_operation(operation, enabled=None):
    active = _ACTIVE.get() if enabled is None else enabled
    return "frontmatter-set-typed" if active and operation == "frontmatter-set" else operation


def literal(prompt):
    """Own only a complete, single-paragraph, explicitly typed assignment."""
    text = prompt.strip()
    if "\n" in text or "\r" in text:
        return None
    text = re.sub(r"^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*", "", text, flags=re.I)
    suffix = r"\s+in\s+(?:(?:this\s+note['’]s|the)\s+)?frontmatter\s*[.!]?$"
    text = re.sub(suffix, "", text, flags=re.I)
    match = re.fullmatch(
        r"(?:set|update|change)\s+(?:the\s+)?(?:frontmatter\s+)?(?:key\s+)?"
        r"(`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)(?:\s+frontmatter\s+(?:value|key))?"
        r"\s+to\s+(?:the\s+)?(?:literal\s+)?(string|integer|boolean|null)"
        r'(?:\s+("(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?))?'
        r"(?:,\s*not\s+(?:a|an)\s+(boolean|string|integer|null))?"
        r"(?:\s+without\s+changing\s+(`?[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*|\[\d+\])*`?))?\s*[.!]?", text, re.I)
    if not match:
        return None
    key, kind, encoded, conflict, protected = match.groups()
    if key.startswith("`") != key.endswith("`"):
        return None
    kind = kind.lower()
    try:
        value = None if encoded is None and kind == "null" else json.loads(encoded)
    except (ValueError, TypeError):
        return None
    expected = {"string": str, "integer": int, "boolean": bool, "null": type(None)}[kind]
    if type(value) is not expected or (kind == "integer" and abs(value) > 9007199254740991):
        return None
    if conflict and conflict.lower() == kind:
        return None
    key = key.strip("`")
    if protected and protected.startswith("`") != protected.endswith("`"):
        return None
    preserve_key = protected.strip("`") if protected else None
    if preserve_key and (key == preserve_key or preserve_key.startswith((key + '.', key + '['))
                         or key.startswith((preserve_key + '.', preserve_key + '['))):
        return None
    return {"key": key, "value_type": kind, "value": value,
            **({"preserve_key": preserve_key} if preserve_key else {})}


def bind(request, packet):
    """Resolve a unique existing scalar through actual Incise keys output."""
    if not isinstance(packet, dict) or not re.fullmatch(r"[a-f0-9]{64}", str(packet.get("hash", ""))):
        return None
    front = packet.get("frontmatter")
    if not isinstance(front, dict) or not isinstance(front.get("keys"), list):
        return None
    entries = [entry for entry in front["keys"] if isinstance(entry, dict) and entry.get("path") == request["key"]]
    if len(entries) != 1:
        return None
    if request.get("preserve_key") and sum(isinstance(entry, dict) and entry.get("path") == request["preserve_key"]
                                           for entry in front["keys"]) != 1:
        return None
    entry = entries[0]
    if (entry.get("kind") not in {"scalar", "null", "item", "block"}
            or entry.get("type") in {"object", "array"} or not isinstance(entry.get("value"), str)):
        return None
    return {"hash": packet["hash"], "arguments": {"key": request["key"], "value": request["value"], "must_exist": True}}


def argument_remedy(prompt, name, args):
    request = literal(prompt)
    if not request or name not in {"frontmatter_edit", "table_edit", "list_edit", "section_edit"} or not isinstance(args, dict):
        return None
    if (name == "frontmatter_edit" and args.get("action") == "set" and args.get("key") == request["key"]
            and type(args.get("value")) is type(request["value"]) and args.get("value") == request["value"]):
        return None
    return (f'The current request assigns metadata key {json.dumps(request["key"])} '
            f'the JSON value {json.dumps(request["value"], ensure_ascii=False)}. '
            'Use the advertised typed metadata tool with that exact key and JSON value, after inspecting the metadata. '
            'Another operation family, key or value would not perform this request. This call was not executed.')
