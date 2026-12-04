"""Refuse conflicting literal item content; preserve prior typed-value guard."""
from pathlib import Path
import shutil
from sensenova_hermes_continuation_v1 import replace_once


def apply_pi(directory):
    directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_intent_values_v2.ts'),directory/'intent-values.ts')
    file=directory/'sensenova-workflow.ts';source=file.read_text()
    source=replace_once(source,'import { typedAssignments, mismatch }','import { typedAssignments, mismatch, listText, listMismatch }')
    needle='\t\tconst family = requestFamily(prompt);\n'
    extra='''\t\tif (event.toolName === "list_edit") {
\t\t\tconst refusal = listMismatch(listText(prompt), args);
\t\t\tif (refusal) return { block: true, reason: refusal };
\t\t}
'''
    file.write_text(replace_once(source,needle,extra+needle))


def apply_hermes(directory):
    directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_intent_values_v2.py'),directory/'intent_values.py')
    file=directory/'safe_routed.py';source=file.read_text()
    source=replace_once(source,'    literal_values: Optional[Dict[str, Any]] = None\n','    literal_values: Optional[Dict[str, Any]] = None\n    literal_item: Optional[str] = None\n')
    needle='literal_values=intent_values.typed_assignments(str(user_message or "")) if self._sense_nova(model) else None';assert source.count(needle)==2
    source=source.replace(needle,needle+', literal_item=intent_values.list_text(str(user_message or "")) if self._sense_nova(model) else None')
    needle='        if state and state.sense_nova and not state.policy and tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and state.family and tool_name != state.family + "_edit":\n'
    extra='''        if state and state.sense_nova and tool_name == "list_edit":
            refusal = intent_values.list_mismatch(state.literal_item, _kwargs.get("args"))
            if refusal:
                return {"action": "block", "message": refusal}
'''
    source=replace_once(source,needle,extra+needle);compile(source,str(file),'exec');file.write_text(source)
