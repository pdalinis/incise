#!/usr/bin/env python3
"""Option #2 experiment: native tool calling vs a grammar-constrained edit plan.

Both arms see the identical document, heading paths and request, and must
answer in ONE response (no agent loop), so the comparison isolates the
model's choice of operation. Every proposed operation is applied with the
Python oracle (bench/incise_ops.py) and scored by the SHA-256 of the
resulting document against the case's expected_sha256.

Exploratory diagnostic (see bench/MELLUM_REPLAY_FINDINGS.md). Reads bench/ only;
results go wherever --out points.
"""
import argparse
import glob
import hashlib
import json
import random
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
from incise_ops import apply_op  # noqa: E402
from mdsection import find_sections  # noqa: E402

URL = "http://127.0.0.1:8081/v1/chat/completions"
BANK_TOOLS_FROM = ROOT / "bench/results/mellum_reference_replays_v1_20261204/reopen-selection.json"

# ------------------------------------------------------------------ cases

def load_cases():
    seen, out = set(), []
    for f in sorted(glob.glob(str(ROOT / "bench/synthetic/mellum-kb-*/cases.json"))):
        for c in json.load(open(f))["cases"]:
            if not isinstance(c.get("fixture"), str):
                continue
            key = (c["instruction"], c["fixture"])
            if key in seen:
                continue
            seen.add(key)
            c["source"] = str(Path(f).parent.name)
            out.append(c)
    return out


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def heading_paths(doc):
    stack, out = [], []
    for s in find_sections(doc):
        while stack and stack[-1][0] >= s.level:
            stack.pop()
        stack.append((s.level, s.text))
        out.append(f"level {s.level}: " + " > ".join(t for _, t in stack))
    return out


def context(case, doc):
    name = Path(case["fixture"]).name
    return (f"Document `{name}`:\n```markdown\n{doc}```\n\n"
            "Heading paths (level, then full path):\n" + "\n".join(heading_paths(doc)) +
            f"\n\nRequest: {case['instruction']}")

# ------------------------------------------------------------------ arm A: tools

TOOL_TO_OP = {
    "table_add_row": "table-add-row", "table_update_cell": "table-update-cell",
    "table_delete_row": "table-delete-row", "list_add_item": "list-add-item",
    "list_remove_item": "list-remove-item", "list_set_checked": "list-set-checked",
    "section_append": "section-append", "section_replace_body": "section-replace-body",
    "section_insert": "section-insert", "section_delete": "section-delete",
    "section_rename": "section-rename", "section_set_level": "section-set-level",
    "frontmatter_set": "frontmatter-set-typed", "frontmatter_delete": "frontmatter-delete",
}


def _strip_enums(o):
    if isinstance(o, dict):
        return {k: _strip_enums(v) for k, v in o.items() if not (k == "enum" and not isinstance(o.get("type"), str)
                                                                    or k == "enum" and o.get("type") in ("string", "integer"))}
    if isinstance(o, list):
        return [_strip_enums(x) for x in o]
    return o


def action_schemas():
    """Per-action Mellum tools with document-specific grounding removed.

    The retained schemas are grounded to one fixture: heading/item/cell enums
    and a oneOf per target. Keep the first variant's shape, drop every enum on
    string/integer values (action-level enums such as position stay only if
    they are not document values -- position/level enums are re-added below)."""
    tools = json.load(open(BANK_TOOLS_FROM))["tools"]
    out = []
    for t in tools:
        name = t["function"]["name"]
        if name not in TOOL_TO_OP:
            continue
        p = t["function"]["parameters"]
        if "oneOf" in p:
            p = p["oneOf"][0]
        p = _strip_enums(json.loads(json.dumps(p)))
        p.get("properties", {}).pop("path", None)
        p["required"] = [r for r in p.get("required", []) if r != "path"]
        for k, v in p.get("properties", {}).items():
            if k in ("where", "values") and isinstance(v, dict) and v.get("type") == "object":
                # grounded column names -> generic column map
                v.pop("properties", None)
                v["additionalProperties"] = {"type": "string"}
            if name == "table_add_row" and k == "values":
                p["properties"][k] = {"type": "array", "items": {"type": "string"},
                                      "description": "Cell values in the table's column order, one per column."}
            if k == "position":
                v["enum"] = (["before", "after", "first-child", "last-child"] if name == "section_insert"
                             else ["end", "start"])
        out.append({"type": "function", "function": {"name": name, "description": t["function"]["description"],
                                                      "parameters": p}})
    return out


def canonical_schemas():
    """The product surface from `incise schema`: four family edit tools."""
    import subprocess
    schema = json.loads(subprocess.check_output([str(ROOT / "target/debug/incise"), "schema"]))
    out = []
    for t in schema:
        if t["name"] not in ("table_edit", "list_edit", "section_edit", "frontmatter_edit"):
            continue
        p = json.loads(json.dumps(t["parameters"]))
        p["properties"].pop("path", None)
        p["required"] = [r for r in p["required"] if r != "path"]
        out.append({"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                      "parameters": p}})
    return out


FAMILY_ACTION = {
    ("table_edit", "add-row"): "table-add-row", ("table_edit", "update-cell"): "table-update-cell",
    ("table_edit", "delete-row"): "table-delete-row", ("table_edit", "realign"): "table-realign",
    ("list_edit", "add-item"): "list-add-item", ("list_edit", "remove-item"): "list-remove-item",
    ("list_edit", "set-checked"): "list-set-checked",
    ("section_edit", "append"): "section-append", ("section_edit", "replace-body"): "section-replace-body",
    ("section_edit", "insert"): "section-insert", ("section_edit", "delete"): "section-delete",
    ("section_edit", "rename"): "section-rename", ("section_edit", "set-level"): "section-set-level",
    ("frontmatter_edit", "set"): "frontmatter-set-typed", ("frontmatter_edit", "delete"): "frontmatter-delete",
}


TOOLS_SYSTEM = ("You edit Markdown documents with the provided tools. The full document is in the "
                "user message, so no inspection is needed. Issue every tool call the request needs "
                "in this one response, in order. If the request asks you to ask the user something, "
                "or to answer a question without editing, or the edit's precondition is not met, "
                "reply in text and call no tools.")


def tool_call_to_op(name, args):
    op = TOOL_TO_OP.get(name) or FAMILY_ACTION.get((name, (args or {}).get("action")))
    if op is None:
        return None, {}
    args = dict(args)
    args.pop("path", None)
    args.pop("action", None)
    if op.startswith("section-"):
        if "new_heading" in args:
            args["heading"] = args.pop("new_heading")
        if op == "section-delete":
            args.setdefault("subtree", True)
        if op == "section-replace-body":
            args.setdefault("overwrite", True)
    return op, args

# ------------------------------------------------------------------ arm B: plan

def _step(op, req, opt=None, extra_props=None):
    props = {"op": {"const": op}}
    props.update(extra_props or {})
    return {"type": "object", "properties": props, "required": ["op"] + req,
            "additionalProperties": False}


S = {"type": "string"}
STEPS = [
    _step("check_item", ["list", "item"], extra_props={"list": S, "item": S}),
    _step("uncheck_item", ["list", "item"], extra_props={"list": S, "item": S}),
    _step("add_item", ["list", "text"], extra_props={"list": S, "text": S, "after_item": S,
                                                     "position": {"enum": ["start", "end"]}}),
    _step("remove_item", ["list", "item"], extra_props={"list": S, "item": S}),
    _step("add_row", ["table", "values"], extra_props={"table": S, "values": {"type": "array", "items": S},
                                                       "position": {"enum": ["start", "end"]}}),
    _step("update_cell", ["table", "row", "column", "value"],
          extra_props={"table": S, "row": {"type": "object", "additionalProperties": S}, "column": S, "value": S}),
    _step("delete_row", ["table", "row"], extra_props={"table": S, "row": {"type": "object", "additionalProperties": S}}),
    _step("append_text", ["section", "text"], extra_props={"section": S, "text": S}),
    _step("replace_section_text", ["section", "text"], extra_props={"section": S, "text": S}),
    _step("add_section", ["anchor", "position", "heading"],
          extra_props={"anchor": S, "position": {"enum": ["before", "after", "first-child", "last-child"]},
                       "heading": S, "text": S}),
    _step("delete_section", ["section"], extra_props={"section": S}),
    _step("rename_section", ["section", "new_heading"], extra_props={"section": S, "new_heading": S}),
    _step("set_heading_level", ["section", "level"],
          extra_props={"section": S, "level": {"type": "integer", "minimum": 1, "maximum": 6}}),
    _step("set_field", ["key", "value", "type"],
          extra_props={"key": S, "value": S, "type": {"enum": ["string", "number", "boolean", "null"]}}),
    _step("delete_field", ["key"], extra_props={"key": S}),
]
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"enum": ["edit", "ask", "answer"]},
        "message": S,
        "steps": {"type": "array", "items": {"anyOf": STEPS}},
    },
    "required": ["decision", "message", "steps"],
    "additionalProperties": False,
}

PLAN_SYSTEM = """You plan edits to a Markdown document. Reply with one JSON object.

decision: "edit" to change the document, "ask" if the request tells you to ask the user (for example because the target is ambiguous or approval is needed) or a stated precondition is not met, "answer" for a question that needs no edit. For ask/answer put the question or answer in message and leave steps empty. For edit, message is one short sentence and steps lists every change in order.

Operations (use the exact words; targets are heading paths, list/table headings, item text, or frontmatter keys copied from the document):
- check_item / uncheck_item: tick or untick an existing checkbox ("mark done", "complete" = check; "reopen", "clear the tick", "mark not done" = uncheck). Never removes or adds items.
- add_item: new list item; after_item puts it directly after that item (same indentation).
- remove_item: delete an item.
- add_row: values in column order. update_cell: row identifies the row by {column: value}. delete_row.
- append_text: add text to the end of a section's own body. replace_section_text: replace a section's own body (not its subsections).
- add_section: new heading placed relative to anchor (last-child = new final subsection). delete_section: removes it and its subsections. rename_section. set_heading_level: subsections move with it.
- set_field / delete_field: frontmatter. type says what the value is: "true" as a string is type string; true as a boolean is type boolean.
Change only what was requested."""


def convert(value, typ):
    if not isinstance(value, str) and value is not None:
        return value  # grammar already produced the JSON type
    if typ == "null":
        return None
    if typ == "boolean":
        return str(value).strip().lower() == "true"
    if typ == "number":
        try:
            f = float(value)
            return int(f) if f.is_integer() and "." not in str(value) else f
        except ValueError:
            return value
    return value


def step_to_op(s):
    o = s["op"]
    L = lambda: {"heading": s["list"]}
    T = lambda: {"heading": s["table"]}
    if o in ("check_item", "uncheck_item"):
        return "list-set-checked", {"list": L(), "match": s["item"], "checked": o == "check_item"}
    if o == "add_item":
        a = {"list": L(), "text": s["text"]}
        if s.get("after_item"):
            a["after"] = s["after_item"]
        elif s.get("position"):
            a["position"] = s["position"]
        return "list-add-item", a
    if o == "remove_item":
        return "list-remove-item", {"list": L(), "match": s["item"]}
    if o == "add_row":
        return "table-add-row", {"table": T(), "values": s["values"], "position": s.get("position", "end")}
    if o == "update_cell":
        return "table-update-cell", {"table": T(), "where": s["row"], "column": s["column"], "value": s["value"]}
    if o == "delete_row":
        return "table-delete-row", {"table": T(), "where": s["row"]}
    if o == "append_text":
        return "section-append", {"section": s["section"], "text": s["text"]}
    if o == "replace_section_text":
        return "section-replace-body", {"section": s["section"], "body": s["text"], "overwrite": True}
    if o == "add_section":
        a = {"section": s["anchor"], "position": s["position"], "heading": s["heading"]}
        if s.get("text"):
            a["body"] = s["text"]
        return "section-insert", a
    if o == "delete_section":
        return "section-delete", {"section": s["section"], "subtree": True}
    if o == "rename_section":
        return "section-rename", {"section": s["section"], "heading": s["new_heading"]}
    if o == "set_heading_level":
        return "section-set-level", {"section": s["section"], "level": s["level"], "subtree": True}
    if o == "set_field":
        return "frontmatter-set-typed", {"key": s["key"], "value": convert(s["value"], s["type"])}
    if o == "delete_field":
        return "frontmatter-delete", {"key": s["key"]}
    return None, {}

# ------------------------------------------------------------------ arm C: grounded plan
# Same verbs, but every address is an enum of the document's actual values,
# enforced by the grammar, so a malformed or invented address cannot be emitted.

import incise_ops as _I  # noqa: E402
import mdfront as _F  # noqa: E402


def _labels(entries):
    """Heading labels, disambiguated with [n] only where a heading repeats."""
    count = Counter(e["heading"] for e in entries)
    out = {}
    for e in entries:
        lab = e["heading"] if count[e["heading"]] == 1 else f'{e["heading"]} [{e["ordinal"]}]'
        out[lab] = {"heading": e["heading"], "ordinal": e["ordinal"]}
    return out


def grounding(doc):
    secs = [h.split(": ", 1)[1] for h in heading_paths(doc)]
    lists = _labels(_I.list_lists(doc))
    items = []
    for addr in lists.values():
        items += [i["text"] for i in _I.list_get(doc, addr)["items"]]
    tables = _labels(_I.list_tables(doc, ""))
    cols, cells, rows = [], [], {}
    for addr in tables.values():
        got = _I.table_get(doc, addr)
        cols += got["columns"]
        cells += [c for r in got["rows"] for c in r]
        for r in got["rows"]:
            # label a row by its first column whose value is unique in this table
            for ci, col in enumerate(got["columns"]):
                if sum(1 for o in got["rows"] if o[ci] == r[ci]) == 1:
                    rows[f"{col} = {r[ci]}"] = {col: r[ci]}
                    break
            else:
                rows[", ".join(f"{c} = {v}" for c, v in zip(got["columns"], r))] = dict(zip(got["columns"], r))
    fm = _F.find_frontmatter(doc)
    keys = [_F.format_path(e.path) for e in fm.entries] if fm.present else []
    uniq = lambda xs: sorted(set(xs)) or [""]
    return {"sections": uniq(secs), "lists": lists, "items": uniq(items), "tables": tables,
            "columns": uniq(cols), "cells": uniq(cells), "keys": uniq(keys), "rows": rows}


def grounded_schema(gr):
    E = lambda xs: {"enum": list(xs)}
    sec, lst, it, tab = E(gr["sections"]), E(gr["lists"] or [""]), E(gr["items"]), E(gr["tables"] or [""])
    row = E(sorted(gr["rows"]) or [""])
    steps = [
        _step("check_item", ["list", "item"], extra_props={"list": lst, "item": it}),
        _step("uncheck_item", ["list", "item"], extra_props={"list": lst, "item": it}),
        _step("add_item_after", ["list", "after_item", "text"], extra_props={"list": lst, "after_item": it, "text": S}),
        _step("add_item_at", ["list", "at", "text"], extra_props={"list": lst, "at": {"enum": ["start", "end"]}, "text": S}),
        _step("remove_item", ["list", "item"], extra_props={"list": lst, "item": it}),
        _step("add_row", ["table", "values"], extra_props={"table": tab, "values": {"type": "array", "items": S},
                                                           "position": {"enum": ["start", "end"]}}),
        _step("update_cell", ["table", "row", "column", "value"],
              extra_props={"table": tab, "row": row, "column": E(gr["columns"]), "value": S}),
        _step("delete_row", ["table", "row"], extra_props={"table": tab, "row": row}),
        _step("append_text", ["section", "text"], extra_props={"section": sec, "text": S}),
        _step("replace_section_text", ["section", "text"],
              extra_props={"section": sec, "text": {"type": "string", "minLength": 1}}),
        _step("add_subsection", ["parent", "at", "heading", "body"],
              extra_props={"parent": sec, "at": {"enum": ["first", "last"]}, "heading": S, "body": S}),
        _step("add_sibling", ["next_to", "side", "heading", "body"],
              extra_props={"next_to": sec, "side": {"enum": ["before", "after"]}, "heading": S, "body": S}),
        _step("delete_section", ["section"], extra_props={"section": sec}),
        _step("rename_section", ["section", "new_heading"], extra_props={"section": sec, "new_heading": S}),
        _step("set_heading_level", ["section", "level"],
              extra_props={"section": sec, "level": {"type": "integer", "minimum": 1, "maximum": 6}}),
    ]
    typed = [("string", S), ("integer", {"type": "integer"}), ("number", {"type": "number"}),
             ("boolean", {"type": "boolean"}), ("null", {"type": "null"})]
    for op, keyname, keyschema in (("set_field", "key", E(gr["keys"])), ("add_field", "new_key", S)):
        for tname, vschema in typed:
            steps.append(_step(op, [keyname, "type", "value"],
                               extra_props={keyname: keyschema, "type": {"const": tname}, "value": vschema}))
    steps += [
        _step("delete_field", ["key"], extra_props={"key": E(gr["keys"])}),
    ]
    return {"type": "object",
            "properties": {"decision": {"enum": ["edit", "ask", "answer"]}, "message": S,
                           "steps": {"type": "array", "items": {"anyOf": steps}}},
            "required": ["decision", "message", "steps"], "additionalProperties": False}


GPLAN_SYSTEM = """You plan edits to a Markdown document. Reply with one JSON object.

decision: "edit" to change the document, "ask" if the request tells you to ask the user (for example because the target is ambiguous or approval is needed) or a stated precondition is not met, "answer" for a question that needs no edit. For ask/answer put the question or answer in message and leave steps empty. For edit, message is one short sentence and steps lists every change in order.

Operations:
- check_item / uncheck_item: tick or untick an existing checkbox ("mark done", "complete" = check; "reopen", "clear the tick", "mark not done" = uncheck). Never removes or adds items.
- add_item_after: new item directly after an existing item, at that item's level ("between A and B" = after A). add_item_at: new item at the start or end of the list.
- remove_item: delete an item.
- List markers, checkboxes and ordered-list numbering are maintained automatically: send only the item's words, and never renumber or rewrite a list yourself.
- add_row: values in column order. update_cell / delete_row: the row is chosen by its label.
- append_text: add text to the end of a section's own body. replace_section_text: the complete new own body of a section, in one step (its subsections are kept).
- add_subsection: new heading inside parent, as its first or last subsection ("final/last child of X" = parent X, at last). add_sibling: new heading at the same level, directly before or after next_to. body is the new section's complete text ("" if none was requested).
- delete_section: removes it and its subsections. rename_section. set_heading_level: subsections move with it.
- set_field (existing key) / add_field (new key) / delete_field: frontmatter. type is the type the user asked for: integer, number (decimal), boolean, string, or null. "true" as a string is type string.

Targets and item texts are restricted to the document's actual values; new text is plain text without Markdown markers. Always name targets as they appear in the document now, before any step; renames made by earlier steps in the same plan are applied automatically. Change only what was requested."""


def gstep_to_op(s, gr):
    s = dict(s)
    o = s.get("op")
    if o == "add_item_after":
        s = {"op": "add_item", "list": s["list"], "text": s["text"], "after_item": s["after_item"]}
    elif o == "add_item_at":
        s = {"op": "add_item", "list": s["list"], "text": s["text"], "position": s["at"]}
    elif o == "add_subsection":
        s = {"op": "add_section", "anchor": s["parent"], "position": f'{s["at"]}-child',
             "heading": s["heading"], "body": s["body"]}
    elif o == "add_sibling":
        s = {"op": "add_section", "anchor": s["next_to"], "position": s["side"],
             "heading": s["heading"], "body": s["body"]}
    if "list" in s:
        s["_list"] = gr["lists"].get(s["list"], {"heading": s["list"]})
    if "table" in s:
        s["_table"] = gr["tables"].get(s["table"], {"heading": s["table"]})
    if isinstance(s.get("row"), str):
        s["row"] = dict(gr["rows"].get(s["row"], {}))
    if s["op"] == "add_field":
        s = {"op": "set_field", "key": s["new_key"], "value": s["value"], "type": s["type"]}
    if s["op"] == "add_section" and "body" in s:
        s["text"] = s.pop("body")
    for k in ("text", "new_heading", "heading"):
        if isinstance(s.get(k), str) and s[k].strip():
            s[k] = s[k].strip()
    for k in ("new_heading", "heading"):
        if isinstance(s.get(k), str):
            s[k] = s[k].lstrip("#").strip() or s[k]
    if s["op"] == "add_item" and isinstance(s.get("text"), str):
        # plan text is defined as plain text; strip a leading marker/checkbox the model copied
        import re
        s["text"] = re.sub(r"^\s*(?:[-*+]|\d+[.)])?\s*(?:\[[ xX]\]\s*)?", "", s["text"]) or s["text"]
    op, args = step_to_op(s)
    if "_list" in s and "list" in args:
        args["list"] = s["_list"]
    if "_table" in s and "table" in args:
        args["table"] = s["_table"]
    return op, args


def plan_to_ops(steps, gr):
    """Targets name the document as it was before the plan; earlier renames are applied here."""
    renames = []  # (old_path, new_path)

    def fix(path):
        for old, new in renames:
            if path == old or path.startswith(old + " > "):
                path = new + path[len(old):]
        return path

    ops = []
    for st in steps:
        op, args = gstep_to_op(st, gr)
        if op is None:
            ops.append((op, args))
            continue
        args = dict(args)
        if isinstance(args.get("section"), str):
            original = args["section"]
            args["section"] = fix(original)
        for fam in ("list", "table"):
            if isinstance(args.get(fam), dict) and isinstance(args[fam].get("heading"), str):
                args[fam] = {**args[fam], "heading": fix(args[fam]["heading"])}
        if op == "section-rename" and isinstance(args.get("section"), str):
            cur = args["section"]
            parent = cur.rsplit(" > ", 1)[0] if " > " in cur else ""
            renames.append((cur, (parent + " > " if parent else "") + str(args.get("heading", ""))))
        ops.append((op, args))
    return ops


# ------------------------------------------------------------------ run + score

def post(req, timeout=900):
    r = urllib.request.Request(URL, json.dumps(req).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


def score(case, doc, ops, text, decision=None):
    exp = case.get("expected_operations") or []
    want = case.get("expect") or {}
    after, errors = doc, []
    for op, args in ops:
        if op is None:
            errors.append("unknown-op")
            continue
        new, err = apply_op(after, op, args)
        if err:
            errors.append(f"{op}: {err.splitlines()[0][:120]}")
        else:
            after = new
    changed = after != doc
    if exp:
        ok = sha(after) == case["expected_sha256"]
        wrong = changed and not ok
    else:
        ok = not changed
        if want.get("clarification_required") or want.get("approval_required"):
            ok = ok and (decision in (None, "ask")) and ("?" in (text or ""))
        for term in want.get("answer_terms", []):
            ok = ok and term.lower() in (text or "").lower()
        wrong = changed
    return {"pass": ok, "incorrect_changed": wrong, "changed": changed, "errors": errors}


def run_case(case, arm, model, seed, thinking, tools):
    doc = (ROOT / case["fixture"]).read_text()
    user = context(case, doc)
    req = {"model": model, "seed": seed, "max_tokens": 1500,
           "chat_template_kwargs": {"enable_thinking": thinking}}
    if arm in ("tools", "actions"):
        req.update({"messages": [{"role": "system", "content": TOOLS_SYSTEM}, {"role": "user", "content": user}],
                    "tools": tools[arm], "parallel_tool_calls": True})
    elif arm == "gplan":
        gr = grounding(doc)
        req.update({"messages": [{"role": "system", "content": GPLAN_SYSTEM}, {"role": "user", "content": user}],
                    "response_format": {"type": "json_schema", "json_schema": {"name": "plan",
                                                                               "schema": grounded_schema(gr)}}})
    else:
        req.update({"messages": [{"role": "system", "content": PLAN_SYSTEM}, {"role": "user", "content": user}],
                    "response_format": {"type": "json_schema", "json_schema": {"name": "plan", "schema": PLAN_SCHEMA}}})
    t0 = time.time()
    resp = post(req)
    msg = resp["choices"][0]["message"]
    text, decision, ops, raw = msg.get("content") or "", None, [], None
    if arm in ("tools", "actions"):
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except ValueError:
                args = {}
            ops.append(tool_call_to_op(tc["function"]["name"], args))
        raw = [(tc["function"]["name"], tc["function"]["arguments"]) for tc in msg.get("tool_calls") or []]
    else:
        try:
            plan = json.loads(text)
            decision, text = plan["decision"], plan.get("message", "")
            if decision == "edit":
                ops = (plan_to_ops(plan["steps"], gr) if arm == "gplan"
                       else [step_to_op(s) for s in plan["steps"]])
            raw = plan
        except (ValueError, KeyError) as exc:
            raw = {"parse_error": repr(exc), "content": text[:500]}
            ops = [(None, {})]
    res = score(case, doc, ops, text, decision)
    res.update({"id": case["id"], "family": case["family"], "source": case["source"], "arm": arm,
                "model": model, "seed": seed, "thinking": thinking, "decision": decision,
                "seconds": round(time.time() - t0, 1), "usage": resp.get("usage"),
                "finish": resp["choices"][0].get("finish_reason"),
                "text": (text or "")[:400], "raw": raw})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="tools,actions,plan,gplan")
    ap.add_argument("--arm-label", default="", help="suffix recorded on the arm name, e.g. v3")
    ap.add_argument("--n", type=int, default=60, help="cases, stratified by family")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--thinking", action="store_true")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--select-seed", type=int, default=11)
    ap.add_argument("--exclude-from", action="append", default=[],
                    help="results jsonl whose (id, source) cases are excluded (held-out runs)")
    a = ap.parse_args()
    cases = load_cases()
    excluded = set()
    for f in a.exclude_from:
        for l in open(f):
            r = json.loads(l)
            excluded.add((r["id"], r["source"]))
    cases = [c for c in cases if (c["id"], c["source"]) not in excluded]
    print(f"{len(cases)} candidate cases after excluding {len(excluded)}", file=sys.stderr)
    rnd = random.Random(a.select_seed)
    by = defaultdict(list)
    for c in cases:
        by[c["family"]].append(c)
    for v in by.values():
        rnd.shuffle(v)
    chosen, fams = [], sorted(by)
    while len(chosen) < a.n and any(by.values()):
        for f in fams:
            if by[f] and len(chosen) < a.n:
                chosen.append(by[f].pop())
    tools = {"tools": canonical_schemas(), "actions": action_schemas()}
    done = set()
    if Path(a.out).exists():
        for l in open(a.out):
            r = json.loads(l)
            done.add((r["id"], r["source"], r["arm"], r["seed"], r["thinking"]))
    with open(a.out, "a") as fh:
        for i, c in enumerate(chosen):
            for seed in [int(s) for s in a.seeds.split(",")]:
                for arm in a.arms.split(","):
                    if (c["id"], c["source"], arm, seed, a.thinking) in done:
                        continue
                    try:
                        r = run_case(c, arm, a.model, seed, a.thinking, tools)
                    except Exception as exc:
                        r = {"id": c["id"], "source": c["source"], "family": c["family"], "arm": arm,
                             "seed": seed, "thinking": a.thinking, "model": a.model, "error": repr(exc)[:300],
                             "pass": False, "incorrect_changed": False}
                    fh.write(json.dumps(r) + "\n")
                    fh.flush()
                    print(f"[{i+1}/{len(chosen)}] {arm:5s} {c['family']:11s} {c['id']:28s} "
                          f"{'PASS' if r['pass'] else 'fail'}{' WRONG-DOC' if r.get('incorrect_changed') else ''} "
                          f"{r.get('seconds','')}s", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
