"""Keep recovery inside the active prepared request, including read-only routes."""
from pathlib import Path
from sensenova_hermes_continuation_v1 import replace_once

LITERAL_GUIDANCE = ('Preserve user-supplied literal text exactly, including capitalization. '
    'For list add-item, text is item content only: omit bullet, number and checkbox markers; '
    'Incise preserves the target list formatting and supplies its task checkbox. '
    'Do not capitalize, paraphrase or decorate quoted item text.')


def apply_pi(directory):
    directory=Path(directory);file=directory/'safe-routed.ts';source=file.read_text()
    source=replace_once(source,'\toptions: SafeRoutedOptions,\n): void {',
        '\toptions: SafeRoutedOptions,\n): { markdownMutationRemedy(toolName: string): string | undefined } {')
    at=source.rfind('\n}');assert source[at:]=='\n}\n'
    source=source[:at]+'''
    return {
        markdownMutationRemedy(toolName) {
            if (!state) return undefined;
            if (state.completed) return "The requested Incise operation already completed. Report its actual result; no further Markdown mutation is permitted this turn.";
            if (!state.spec.write) return `This prepared request is read-only. Use ${state.spec.schema.name} to inspect and report; no Markdown edit was requested.`;
            if (toolName !== state.spec.schema.name) return `Incise already resolved this edit. Use ${state.spec.schema.name} with its advertised arguments for this prepared request.`;
            return undefined;
        },
    };
'''.replace('    ','\t')+source[at:]
    file.write_text(source)
    file=directory/'index.ts';source=file.read_text()
    source=replace_once(source,'\tif (senseNovaWorkflow) installSenseNovaWorkflow(pi, binary);',
        '\tlet routeControl: ReturnType<typeof installSafeRoutedProfile> | undefined;\n\tif (senseNovaWorkflow) installSenseNovaWorkflow(pi, binary, name => routeControl?.markdownMutationRemedy(name));')
    source=replace_once(source,'\t\tinstallSafeRoutedProfile(pi, binary, {','\t\trouteControl = installSafeRoutedProfile(pi, binary, {');file.write_text(source)
    file=directory/'sensenova-workflow.ts';source=file.read_text()
    source=replace_once(source,'export function installSenseNovaWorkflow(pi: ExtensionAPI, binary: ResolvedBinary): void {',
        'export function installSenseNovaWorkflow(pi: ExtensionAPI, binary: ResolvedBinary, preparedRemedy?: (name: string) => string | undefined): void {')
    source=replace_once(source,'["edit", "write", "patch", "write_file", "section_edit"].includes(event.toolName)',
        '["edit", "write", "patch", "write_file", "table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName)')
    old='''        if (typeof path !== "string" || !/\\.(?:md|markdown)$/i.test(path)) return;
        const policy = senseNovaRequestPolicy(prompt);
        if (policy && (policy.mode === "read-only" || event.toolName !== "section_edit")) return { block: true, reason: policy.context };
        const family = requestFamily(prompt);
        // A section replacement can silently reconstruct a table/list. Preserve
        // those families' narrower operations for an unambiguous current request.
        if (event.toolName === "section_edit") {
            if (family === "table" || family === "list" || family === "frontmatter") return { block: true, reason: remedy(family) };
            return;
        }
        if (family) return { block: true, reason: remedy(family) };'''.replace('    ','\t')
    new='''        const native = ["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName);
        const markdown = typeof path === "string" && /\\.(?:md|markdown)$/i.test(path);
        if (!native && !markdown) return;
        const prepared = preparedRemedy?.(event.toolName);
        if (prepared) return { block: true, reason: prepared };
        const policy = senseNovaRequestPolicy(prompt);
        if (policy) return { block: true, reason: policy.context };
        const family = requestFamily(prompt);
        if (native) {
            if (family && event.toolName !== `${family}_edit`) return { block: true, reason: remedy(family) };
            return;
        }
        if (typeof path !== "string") return;
        if (family) return { block: true, reason: remedy(family) };'''.replace('    ','\t')
    source=replace_once(source,old,new);file.write_text(source)
    file=directory/'workflow-inspection.ts';source=file.read_text()
    source=replace_once(source,'Report the actual file, changes and check status.',
        'Report the actual file, changes and check status. '+LITERAL_GUIDANCE)
    file.write_text(source)


def apply_hermes(directory):
    file=Path(directory)/'safe_routed.py';source=file.read_text()
    needle='''        if state.family:
            from . import markdown_guard
            return {"action": "block", "message": markdown_guard.remedy(state.family)}
'''
    extra='''        if state.spec:
            if state.completed:
                return {"action": "block", "message": "The requested Incise operation already completed. Report its actual result; no further Markdown mutation is permitted this turn."}
            name = state.spec.schema["name"]
            if not state.spec.write:
                return {"action": "block", "message": "This prepared request is read-only. Use " + name + " to inspect and report; no Markdown edit was requested."}
            return {"action": "block", "message": "Incise already resolved this edit. Use " + name + " with its advertised arguments for this prepared request."}
'''
    source=replace_once(source,needle,extra+needle)
    old='''        if state and state.sense_nova and not state.policy and tool_name == "section_edit" and state.family in {"table", "list", "frontmatter"}:'''
    new='''        if state and state.sense_nova and not state.policy and tool_name in {"table_edit", "list_edit", "section_edit", "frontmatter_edit"} and state.family and tool_name != state.family + "_edit":'''
    family_guard=new+'''
            from . import markdown_guard
            return {"action": "block", "message": markdown_guard.remedy(state.family)}
'''
    source=replace_once(source,old+'''
            from . import markdown_guard
            return {"action": "block", "message": markdown_guard.remedy(state.family)}
''','')
    needle='''        if state and state.sense_nova and state.completed and mutator:
            return {"action": "block", "message": "The requested Incise operation already succeeded. "
                    "No further Incise mutation is permitted for this request."}
'''
    extra='''        if state and state.sense_nova and state.spec and mutator and tool_name != state.spec.schema["name"]:
            name = state.spec.schema["name"]
            if not state.spec.write:
                return {"action": "block", "message": "This prepared request is read-only. Use " + name + " to inspect and report; no Markdown edit was requested."}
            return {"action": "block", "message": "Incise already resolved this edit. Use " + name + " with its advertised arguments for this prepared request."}
'''
    source=replace_once(source,needle,needle+extra+family_guard)
    import ast
    tree=ast.parse(source)
    guidance=next(node for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUIDANCE' for t in node.targets))
    original=ast.literal_eval(guidance.value)
    source=replace_once(source,'GUIDANCE = '+repr(original),'GUIDANCE = '+repr(original+'\n'+LITERAL_GUIDANCE))
    compile(source,str(file),'exec');file.write_text(source)


def hermes_test_contract(directory):
    """A retired approval restriction yields to the new prepared tool, not a hidden mutator."""
    file=Path(directory)/'test_plugin.py';source=file.read_text()
    old='''        check("SenseNova later ordinary request retires the prior restriction",
              adapter.pre_tool_call("list_edit", session_id="policy", task_id="task") is None)'''
    new='''        current = adapter._states[adapter._key("policy", "task")]
        check("SenseNova later ordinary request retires approval and selects its prepared tool",
              current.policy is None and current.spec is not None and
              adapter.pre_tool_call(current.spec.schema["name"], session_id="policy", task_id="task") is None and
              current.spec.schema["name"] in adapter.pre_tool_call("list_edit", session_id="policy", task_id="task")["message"])'''
    file.write_text(replace_once(source,old,new))
