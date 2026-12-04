"""Private Pi fallback pre-inspection with hash-guarded standard mutations."""
from pathlib import Path
from sensenova_hermes_continuation_v1 import replace_once


def build_plugin(directory):
    directory=Path(directory)
    helper=Path(__file__).with_suffix('.ts').read_text()
    helper=helper.replace('../plugins/pi/extension/runner.ts','./runner.ts').replace('../plugins/pi/extension/normalize.ts','./normalize.ts')
    (directory/'workflow-inspection.ts').write_text(helper)
    file=directory/'index.ts';source=file.read_text()
    source=replace_once(source,'import { installSenseNovaWorkflow } from "./sensenova-workflow.ts";',
        'import { installSenseNovaWorkflow } from "./sensenova-workflow.ts";\nimport { inspectBeforeEdit, type Inspection } from "./workflow-inspection.ts";')
    source=replace_once(source,'function registerTool(pi: ExtensionAPI, binary: ResolvedBinary, schema: ToolSchema): void {',
        'function registerTool(pi: ExtensionAPI, binary: ResolvedBinary, schema: ToolSchema, workflow: boolean): void {')
    source=replace_once(source,'registerTool(pi, binary, schema);','registerTool(pi, binary, schema, profile === "auto" || profile === "safe-routed");')
    old='''            const call = async () => runIncise(
                pi.exec.bind(pi),
                binary.path,
                argvFor(schema.name, invocation.operation, invocation.path, invocation.args),
                signal,
            );'''.replace('    ','\t')
    new='''            let inspection: Inspection | undefined;
            const call = async () => {
                const argv = argvFor(schema.name, invocation.operation, invocation.path, invocation.args);
                if (workflow && invocation.write && ctx.model?.id === "sensenova-loop-9b-q8" &&
                    pi.getActiveTools().some(name => ["bash", "edit", "write"].includes(name))) {
                    inspection = await inspectBeforeEdit(pi.exec.bind(pi), binary.path, invocation.operation, invocation.path, invocation.args, signal);
                    argv.push("--if-match", inspection.hash);
                }
                return runIncise(pi.exec.bind(pi), binary.path, argv, signal);
            };'''.replace('    ','\t')
    source=replace_once(source,old,new)
    source=replace_once(source,'text: String(result.payload.description ?? "")',
        'text: String(result.payload.description ?? "") + (inspection ? `\\nIncise inspected ${inspection.readers.join(" and ")} at the edit input hash.` : "")')
    source=replace_once(source,'\t\t\t\t\t\tchanged: Boolean(result.payload.changed),',
        '\t\t\t\t\t\tchanged: Boolean(result.payload.changed),\n\t\t\t\t\t\t...(inspection ? { inspection: { ...inspection, guarded: true } } : {}),')
    file.write_text(source)
    file=directory/'sensenova-workflow.ts';source=file.read_text()
    source=replace_once(source,'import { runIncise } from "./runner.ts";',
        'import { runIncise } from "./runner.ts";\nimport { WORKFLOW_GUIDANCE } from "./workflow-inspection.ts";')
    source=replace_once(source,'\tpi.on("before_agent_start", event => { prompt = "prompt" in event ? event.prompt : ""; });', '''
    pi.on("before_agent_start", (event, ctx) => {
        prompt = "prompt" in event ? event.prompt : "";
        if (!enabled(ctx?.model) || !("prompt" in event)) return;
        if (event.systemPromptOptions && event.systemPromptOptions.forceSystemPrompt === undefined) {
            event.systemPromptOptions.sections.incise_workflow = WORKFLOW_GUIDANCE;
            return;
        }
        return { systemPrompt: `${event.systemPrompt}\\n\\n${WORKFLOW_GUIDANCE}` };
    });'''.replace('    ','\t'))
    source=replace_once(source,'{ type: "text", text }], details:', '{ type: "text", text: "\\n" + text }], details:')
    file.write_text(source)
