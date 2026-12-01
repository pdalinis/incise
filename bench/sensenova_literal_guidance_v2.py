"""Distinguish item content and typed values from their display delimiters."""
import ast
import json
from pathlib import Path
from sensenova_prepared_guard_v1 import LITERAL_GUIDANCE
from sensenova_hermes_continuation_v1 import replace_once

GUIDANCE = ('For list add-item, text is only the item content: omit bullet, number and checkbox markers. '
    'Incise supplies the target list formatting and task checkbox. Preserve the content inside user quotation marks exactly, including capitalization; '
    'quotation marks delimit that content unless the user explicitly requests them as content. '
    'For frontmatter_edit, pass the requested JSON value directly. For example, the string alpha is value="alpha", '
    'not a string containing additional quote characters; Incise supplies YAML quoting. '
    'Pass integers, booleans and null as JSON values of those types. Compare actual values with the request; a clean structural check alone does not prove their correctness.')


def apply_pi(directory):
    file=Path(directory)/'workflow-inspection.ts';source=file.read_text()
    file.write_text(replace_once(source,LITERAL_GUIDANCE,json.dumps(GUIDANCE)[1:-1]))


def apply_hermes(directory):
    file=Path(directory)/'safe_routed.py';source=file.read_text();tree=ast.parse(source)
    node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUIDANCE' for t in n.targets))
    old=ast.literal_eval(node.value);new=replace_once(old,LITERAL_GUIDANCE,GUIDANCE)
    source=replace_once(source,'GUIDANCE = '+repr(old),'GUIDANCE = '+repr(new))
    compile(source,str(file),'exec');file.write_text(source)
