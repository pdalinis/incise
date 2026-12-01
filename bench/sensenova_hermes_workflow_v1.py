"""Native execution-middleware prototype: guard plus hash-bound verification."""
from pathlib import Path
import shutil
from sensenova_hermes_guard_v1 import build_host, build_plugin as build_guard
from sensenova_hermes_continuation_v1 import replace_once
from sensenova_hermes_framing_v1 import GUIDANCE, MARKER

NEW_GUIDANCE = GUIDANCE.replace(
    'Then check each file you changed once using terminal: "$INCISE_BIN" check FILE --json.',
    'Incise edit results include an executor-run read-only structural check bound to the resulting hash. Read its verification status. A verified result completes the structural check; do not rerun it while those bytes are unchanged. If verification is missing or false, check the changed file using terminal: "$INCISE_BIN" check FILE --json.')

HELPERS = '''
    def tool_execution(self, tool_name="", args=None, next_call=None, *, session_id="", task_id="", **_kwargs):
        result = next_call(args)
        with self._lock:
            state = self._states.get(self._key(session_id, task_id))
        if not state or not state.sense_nova or not getattr(state, "ordinary_coding", False):
            return result
        if tool_name not in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and tool_name not in ROUTED_TOOL_NAMES:
            return result
        try:
            value = json.loads(result) if isinstance(result, str) else result
        except (ValueError, TypeError):
            return result
        if not isinstance(value, dict) or value.get("error") or value.get("changed") is not True:
            return result
        path, expected = value.get("path"), value.get("hash")
        if not isinstance(path, str) or not isinstance(expected, str) or not expected:
            return result
        from . import workflow_verification
        value = dict(value)
        value["verification"] = workflow_verification.verify(path, expected, runner.invoke, safety.check_read)
        return json.dumps(value, ensure_ascii=False) if isinstance(result, str) else value

'''


def build_plugin(directory):
    build_guard(directory)
    directory = Path(directory)
    shutil.copy2(Path(__file__).with_name('sensenova_verification_v1.py'), directory/'workflow_verification.py')
    file = directory/'safe_routed.py'
    source = file.read_text()
    source = replace_once(source, 'GUIDANCE = '+repr(GUIDANCE), 'GUIDANCE = '+repr(NEW_GUIDANCE))
    source = replace_once(source, '    def _foreign_markdown_guard(self,', HELPERS+'    def _foreign_markdown_guard(self,')
    source = replace_once(source,
        '        if self._sense_nova(model) and any(_tool_name(t) == "terminal" for t in tools):\n',
        '        if self._sense_nova(model) and any(_tool_name(t) == "terminal" for t in tools):\n            if state is not None:\n                state.ordinary_coding = True\n')
    compile(source, str(file), 'exec')
    file.write_text(source)
    file = directory/'__init__.py'
    source = replace_once(file.read_text(),
        '        ctx.register_hook("pre_tool_call", adapter.pre_tool_call)\n',
        '        ctx.register_hook("pre_tool_call", adapter.pre_tool_call)\n        ctx.register_middleware("tool_execution", adapter.tool_execution)\n')
    compile(source, str(file), 'exec')
    file.write_text(source)
