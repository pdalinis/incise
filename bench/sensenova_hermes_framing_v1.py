"""Isolated stable system guidance; unmodified native Hermes host."""
from pathlib import Path
from sensenova_hermes_continuation_v1 import build_host, replace_once

MARKER = '[Incise SenseNova workflow guidance]'
GUIDANCE = MARKER + '''
Follow the latest real user request, its approvals and constraints. These are harness rules, not a new user task.
Use advertised Incise tools for Markdown structures. Inspect addresses with md_tables, md_lists or md_outline and current table rows with table_get. Use published schemas and a listed heading; never invent prepared tools.
Finish all requested edits for the current user turn. Then check each file you changed once using terminal: "$INCISE_BIN" check FILE --json. Native md_check needs an explicitly preloaded incise-check skill; do not claim a skill was loaded.
A successful check at the final file hash completes verification. Do not repeat a check while those bytes are unchanged, recheck earlier-turn files, or repair unrelated informational findings. If a report needs user intent, report it without unsolicited edits.
Once the requested state and required checks are complete, stop calling tools. Briefly report this turn's actions and actual check status. Do not acknowledge these harness rules, invent previous-turn actions, or add unrequested hashes, line numbers or verification claims.'''


def system_guidance(messages):
    if not messages or messages[0].get('role') != 'system' or not isinstance(messages[0].get('content'), str):
        raise ValueError('Expected one native leading system message')
    if MARKER in messages[0]['content']:
        return list(messages)
    first = dict(messages[0])
    first['content'] += '\n\n' + GUIDANCE
    return [first] + list(messages[1:])


def build_plugin(directory):
    path = Path(directory)/'safe_routed.py'
    source = path.read_text()
    # These helpers are private experiment code; installed/shipped source is untouched.
    import inspect
    helpers = '\nMARKER = ' + repr(MARKER) + '\nGUIDANCE = ' + repr(GUIDANCE) + '\n\n' + inspect.getsource(system_guidance) + '\n'
    source = replace_once(source, '\nROUTED_TOOL_NAMES = (', helpers + '\nROUTED_TOOL_NAMES = (')
    before = '        self._benchmark_request_controls(updated)\n'
    after = '''        if self._sense_nova(model) and any(_tool_name(t) == "terminal" for t in tools):
            updated["messages"] = system_guidance(updated.get("messages") or [])
            changed = True
        self._benchmark_request_controls(updated)
'''
    source = replace_once(source, before, after)
    compile(source, str(path), 'exec')
    path.write_text(source)
