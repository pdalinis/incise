"""Private Hermes candidate: actual pre-inspection and guarded fallback writes."""
from pathlib import Path
import shutil
from sensenova_hermes_family_v1 import build_host, build_plugin as build_family, MARKER
from sensenova_hermes_workflow_v1 import HELPERS, NEW_GUIDANCE
from sensenova_hermes_continuation_v1 import replace_once

INSPECTED_EXECUTION='''
    def tool_execution(self, tool_name="", args=None, next_call=None, *, session_id="", task_id="", **_kwargs):
        with self._lock:
            state = self._states.get(self._key(session_id, task_id))
        enabled = bool(state and state.sense_nova and getattr(state, "ordinary_coding", False))
        inspection = None
        if enabled and tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and isinstance(args, dict):
            from . import workflow_inspection
            path = args.get("path") or args.get("file")
            if isinstance(path, str) and path.strip() and not safety.check_write(os.path.expanduser(path)):
                try:
                    inspection = workflow_inspection.inspect_before_edit(tool_name, args, runner.invoke, safety.check_read)
                except workflow_inspection.InspectionError as error:
                    return self.tool_error(str(error), exitCode=error.code, stale=error.code == 3)
        if inspection:
            with workflow_inspection.input_guard(inspection["path"], inspection["hash"]):
                result = next_call(args)
        else:
            result = next_call(args)
        if not enabled:
            return result
        if tool_name not in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and tool_name not in ROUTED_TOOL_NAMES:
            return result
        try:
            value = json.loads(result) if isinstance(result, str) else result
        except (ValueError, TypeError):
            return result
        if not isinstance(value, dict) or value.get("error"):
            return result
        value = dict(value)
        if inspection:
            value["inspection"] = {**inspection, "guarded": True}
        path, expected = value.get("path"), value.get("hash")
        if value.get("changed") is True and isinstance(path, str) and isinstance(expected, str) and expected:
            from . import workflow_verification
            value["verification"] = workflow_verification.verify(path, expected, runner.invoke, safety.check_read)
        return json.dumps(value, ensure_ascii=False) if isinstance(result, str) else value

'''


def build_plugin(directory):
    build_family(directory);directory=Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_inspection_v1.py'),directory/'workflow_inspection.py')
    file=directory/'safe_routed.py';source=replace_once(file.read_text(),HELPERS,INSPECTED_EXECUTION)
    guidance=NEW_GUIDANCE+'''\nIncise also performs actual CLI structural inspection (tables/rows, lists, outline or keys) before fallback edits and binds each edit to that input hash. Prepared operations already resolve their targets. Use actual inspection receipts rather than repeating unchanged discovery; do not claim you personally issued a reader call that only the host performed. Structural checks do not prove task completion: finish every requested value and step before reporting completion.'''
    source=replace_once(source,'GUIDANCE = '+repr(NEW_GUIDANCE),'GUIDANCE = '+repr(guidance))
    compile(source,str(file),'exec');file.write_text(source)
    file=directory/'__init__.py';source=file.read_text()
    old='''    with _serialize_write(path):
        code, payload, _ = runner.invoke([op, path, "--args", json.dumps(normalized)])'''
    new='''    with _serialize_write(path):
        from . import workflow_inspection
        argv = [op, path, "--args", json.dumps(normalized)]
        expected = workflow_inspection.current_input_hash(path)
        if expected:
            argv += ["--if-match", expected]
        code, payload, _ = runner.invoke(argv)'''
    source=replace_once(source,old,new);compile(source,str(file),'exec');file.write_text(source)
