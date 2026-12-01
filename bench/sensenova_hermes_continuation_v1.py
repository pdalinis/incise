"""Build isolated, hash-guarded Hermes/Incise experiment overlays; never patch installs."""
import hashlib
from pathlib import Path

OLD_SUMMARY = '''        response = _managed_summary_call(
            agent, api_request_id, summary_kwargs,
'''
NEW_SUMMARY = '''        from hermes_cli.middleware import apply_llm_request_middleware
        controlled = apply_llm_request_middleware(
            summary_kwargs,
            session_id=agent.session_id or "",
            task_id=getattr(agent, "_current_task_id", "") or "",
            turn_id=getattr(agent, "_current_turn_id", "") or "",
            platform=agent.platform or "", model=agent.model,
            provider=agent.provider, base_url=agent.base_url, api_mode=agent.api_mode,
            api_request_id=api_request_id, call_role="iteration_summary",
            retry_count=retry_count,
        ).payload
        response = _managed_summary_call(
            agent, api_request_id, controlled,
'''

OLD_FALLBACK = '''        else:
            narrowed = foreign + standard
            reason = "Incise standard fallback"
'''
NEW_FALLBACK = '''        else:
            narrowed = foreign + standard
            reason = "Incise standard fallback"
            if self._sense_nova(model):
                from . import schema_cache
                schemas = schema_cache.edit_tools() + schema_cache.structural_tools()
                narrowed = foreign + [{"type": "function", "function": schema}
                                     for schema in schemas if schema["name"] in self.standard_tools]
                guidance = (
                    "For Markdown tables, lists, sections and frontmatter, use the advertised "
                    "Incise tools. Inspect with md_tables, md_lists or md_outline first. "
                    "Use standard tools with their published schemas; do not discover or call "
                    "prepared *_target tools unless Incise explicitly resolved this request. "
                    "After mutations, run the version-matched CLI through terminal: "
                    "\\\"$INCISE_BIN\\\" check FILE --json. The native md_check tool requires an "
                    "explicitly preloaded incise-check skill; do not claim that skill was loaded. "
                    "Preserve unrelated content and report only actions that actually completed."
                )
                reason = "Experimental SenseNova direct standard fallback"
'''


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Expected exactly one pinned replacement site; no overlay written')
    return source.replace(old, new, 1)


def build_host(source, digest, destination):
    source = Path(source)
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError('Host source hash changed; no overlay written')
    changed = replace_once(source.read_text(), OLD_SUMMARY, NEW_SUMMARY)
    compile(changed, str(source), 'exec')
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    (destination/'chat_completion_helpers.py').write_text(changed)


def build_plugin(directory):
    path = Path(directory)/'safe_routed.py'
    changed = replace_once(path.read_text(), OLD_FALLBACK, NEW_FALLBACK)
    compile(changed, str(path), 'exec')
    path.write_text(changed)
