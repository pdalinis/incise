"""Current-family fallback menus and structural-write guard, private candidate."""
import inspect
import re
from pathlib import Path
from sensenova_hermes_workflow_v1 import build_host, build_plugin as build_workflow, MARKER
from sensenova_hermes_continuation_v1 import replace_once


def request_family(prompt):
    words = re.sub(r'`[^`\n]*`|"[^"\n]*"|“[^”\n]*”', ' ', prompt)
    words = re.sub(r'(?:^|[.!?]\s+)(?:preserve|keep)\b[^.!?]*', ' ', words, flags=re.I)
    families = [name for name, pattern in [
        ('frontmatter', r'\bfrontmatter\b'), ('table', r'\btables?\b'),
        ('list', r'\b(?:lists?|tasks?|checkbox(?:es)?)\b'), ('section', r'\b(?:sections?|subsections?|headings?)\b')]
        if re.search(pattern, words, re.I)]
    return families[0] if len(families) == 1 else None


def build_plugin(directory):
    build_workflow(directory)
    file=Path(directory)/'safe_routed.py'
    source=file.read_text()
    source=replace_once(source, '\nROUTED_TOOL_NAMES = (', '\n'+inspect.getsource(request_family)+'\nROUTED_TOOL_NAMES = (')
    source=replace_once(source, '    sense_nova: bool = False\n', '    sense_nova: bool = False\n    family: Optional[str] = None\n')
    needle='sense_nova=self._sense_nova(model)'
    assert source.count(needle)==2
    source=source.replace(needle, needle+', family=request_family(str(user_message or ""))')
    source=replace_once(source, '        hint = None\n', '        hint = state.family\n')
    source=replace_once(source, '        denied = safety.check_read(path)\n', '''        if state.family:
            from . import markdown_guard
            return {"action": "block", "message": markdown_guard.remedy(state.family)}
        denied = safety.check_read(path)
''')
    source=replace_once(source, '        mutator = tool_name in {"table_edit",', '''        if state and state.sense_nova and not state.policy and tool_name == "section_edit" and state.family in {"table", "list", "frontmatter"}:
            from . import markdown_guard
            return {"action": "block", "message": markdown_guard.remedy(state.family)}
        mutator = tool_name in {"table_edit",''')
    source=replace_once(source, '            reason = "Incise standard fallback"\n', '''            reason = "Incise standard fallback"
            if state and state.sense_nova and state.family and any(_tool_name(t) == "terminal" for t in foreign):
                mutators = {"table_edit", "list_edit", "section_edit", "frontmatter_edit"}
                narrowed = [t for t in narrowed if _tool_name(t) not in mutators or _tool_name(t) == state.family + "_edit"]
                reason = "Incise current-request family fallback"
''')
    compile(source,str(file),'exec');file.write_text(source)
    file=Path(directory)/'request_policy.py'
    source=replace_once(file.read_text(),r'(?:the\s+file|this\s+(?:file|document)|anything)',r'(?:the\s+file|(?:(?:any|the|these|all)\s+)?files|this\s+(?:file|document)|anything)')
    compile(source,str(file),'exec');file.write_text(source)
