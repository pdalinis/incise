"""Add a refusal-only guard for explicit typed current-request assignments."""
from pathlib import Path
import shutil
from sensenova_hermes_continuation_v1 import replace_once


def apply_pi(directory):
    directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_intent_values_v1.ts'),directory/'intent-values.ts')
    file=directory/'sensenova-workflow.ts';source=file.read_text()
    source=replace_once(source,'import { WORKFLOW_GUIDANCE } from "./workflow-inspection.ts";',
        'import { WORKFLOW_GUIDANCE } from "./workflow-inspection.ts";\nimport { typedAssignments, mismatch } from "./intent-values.ts";')
    needle='\t\tconst family = requestFamily(prompt);\n'
    extra='''\t\tif (event.toolName === "frontmatter_edit") {
\t\t\tconst refusal = mismatch(typedAssignments(prompt), args);
\t\t\tif (refusal) return { block: true, reason: refusal };
\t\t}
'''
    source=replace_once(source,needle,extra+needle);file.write_text(source)


def apply_hermes(directory):
    directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_intent_values_v1.py'),directory/'intent_values.py')
    file=directory/'safe_routed.py';source=file.read_text()
    source=replace_once(source,'from . import request_policy, runner, safety','from . import intent_values, request_policy, runner, safety')
    source=replace_once(source,'    family: Optional[str] = None\n','    family: Optional[str] = None\n    literal_values: Optional[Dict[str, Any]] = None\n')
    needle='family=request_family(str(user_message or ""))';assert source.count(needle)==2
    source=source.replace(needle,needle+', literal_values=intent_values.typed_assignments(str(user_message or "")) if self._sense_nova(model) else None')
    needle='        if state and state.sense_nova and not state.policy and tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and state.family and tool_name != state.family + "_edit":\n'
    extra='''        if state and state.sense_nova and tool_name == "frontmatter_edit":
            refusal = intent_values.mismatch(state.literal_values, _kwargs.get("args"))
            if refusal:
                return {"action": "block", "message": refusal}
'''
    source=replace_once(source,needle,extra+needle);compile(source,str(file),'exec');file.write_text(source)
