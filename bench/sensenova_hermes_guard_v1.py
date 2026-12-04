"""Private native guard + stable framing candidate; no installed-host patch."""
import shutil
from pathlib import Path
from sensenova_hermes_framing_v1 import build_host, build_plugin as build_framing, MARKER
from sensenova_hermes_continuation_v1 import replace_once

GUARD_HELPER = '''
    def _foreign_markdown_guard(self, state, tool_name, args):
        if not state or not state.sense_nova or tool_name not in {"patch", "write_file", "edit", "write"} or not isinstance(args, dict):
            return None
        path = args.get("path") or args.get("file_path")
        if not isinstance(path, str) or Path(path).suffix.lower() not in {".md", ".markdown"}:
            return None
        if state.policy:
            return {"action": "block", "message": state.policy.context}
        denied = safety.check_read(path)
        if denied:
            return {"action": "block", "message": denied}
        try:
            with open(path, encoding="utf-8", newline="") as handle:
                before = handle.read()
            exists = True
        except FileNotFoundError:
            before, exists = "", False
        except (OSError, UnicodeError):
            return {"action": "block", "message": "Cannot inspect these Markdown bytes safely. Use the Incise structural readers before editing."}
        from . import markdown_guard
        hint = None
        if state.spec and state.spec.write:
            kind = str(state.spec.kind).replace("_", "-").split("-")[0]
            hint = kind if kind in {"frontmatter", "table", "list", "section"} else None
        family = markdown_guard.generic_change(tool_name, args, before, exists, hint)
        return {"action": "block", "message": markdown_guard.remedy(family)} if family else None

'''


def build_plugin(directory):
    build_framing(directory)
    directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_markdown_guard_v1.py'),directory/'markdown_guard.py')
    file=directory/'safe_routed.py'
    source=file.read_text()
    source=replace_once(source,'    def pre_tool_call(self, tool_name="",',GUARD_HELPER+'    def pre_tool_call(self, tool_name="",')
    old='''        mutator = tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} or (
'''
    new='''        blocked = self._foreign_markdown_guard(state, tool_name, _kwargs.get("args"))
        if blocked:
            return blocked
        mutator = tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} or (
'''
    source=replace_once(source,old,new)
    compile(source,str(file),'exec')
    file.write_text(source)
