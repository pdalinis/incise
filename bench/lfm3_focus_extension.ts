/** Evaluation-only adapter. Live wiki collection still requires a confined host. */
import { pathToFileURL } from "node:url";
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import type { TSchema } from "../plugins/pi/node_modules/typebox/build/type/index.mjs";
import { Lfm3Focus, type FocusTool } from "../plugins/pi/extension/lfm3-focus.ts";
import { ROUTED_TOOL_NAMES } from "../plugins/pi/extension/safe-routed.ts";

const STANDARD = new Set(["table_edit", "list_edit", "section_edit", "frontmatter_edit", "table_get", "md_tables", "md_lists", "md_outline"]);
const ROUTES = new Set<string>(ROUTED_TOOL_NAMES);
const NATIVE_WRITES = new Set(["edit", "write"]);
const GUIDANCE = "For Markdown work, discover the file through the wiki index and required instructions first. Use md_focus with that file and structure kind; copy the exact heading when needed. It inspects the source and offers short flat semantic tools for that target. Emit all required tool fields before any optional fields. Each successful edit closes its focus. Stop when the original request is complete; focus again only for another requested edit or required follow-up. Preserve every user constraint and ask when the file, item or intended change is ambiguous. Read-only questions require no edits. Use incise_standard only for a requested operation the focus tools cannot represent, such as a prose correction or creating a new document; continue following the wiki's structured-editing instructions.";

export default async function extension(pi: ExtensionAPI) {
	const extensionPath = process.env.INCISE_LFM3_PACKAGE_EXTENSION;
	if (!extensionPath) throw new Error("Set the frozen package extension for this evaluation.");
	const { default: packaged } = await import(pathToFileURL(extensionPath).href);
	if (process.env.INCISE_FOCUS_INTEGRATION === "package") {
		if (process.env.INCISE_FOCUS_ENABLED !== "1" || process.env.INCISE_LFM3_FOCUS !== "1") throw new Error("Package focus evaluation requires both explicit opt-ins.");
		return packaged(pi);
	}
	if (process.env.INCISE_FOCUS_ENABLED !== "1") return packaged(pi);
	if (process.env.INCISE_PROFILE !== "lfm3-routed" || !process.env.INCISE_BIN) throw new Error("The focus candidate requires the explicit LFM3 profile and binary.");
	const engine = new Lfm3Focus(pi.exec.bind(pi), process.env.INCISE_BIN);
	const own = new Set(["md_focus", "incise_standard"]);
	let base: string[] = [];
	let hidden: string[] = [];
	let enabled = false;
	let standard = false;
	const invalidateRefocus = (event: { toolName: string }) => {
		if (event.toolName === "md_focus" && engine.resetIfIdle()) activate();
	};
	// SDK schema rejection and truncated calls precede tool_call. Serialize
	// focus transitions so a later rejected call cannot leave an earlier one live.
	pi.on("tool_execution_start", invalidateRefocus);
	pi.on("tool_call", invalidateRefocus);

	const activate = () => {
		if (!enabled) return;
		if (standard) {
			const foreign = pi.getActiveTools().filter(n => !own.has(n) && !STANDARD.has(n) && !NATIVE_WRITES.has(n));
			pi.setActiveTools([...new Set([...base, ...foreign, "md_focus"])]);
			return;
		}
		const focused = engine.tools();
		for (const tool of focused) register(tool);
		const foreign = pi.getActiveTools().filter(n => !own.has(n) && !STANDARD.has(n) && !NATIVE_WRITES.has(n));
		hidden = base.filter(n => STANDARD.has(n) || NATIVE_WRITES.has(n));
		pi.setActiveTools([...foreign, "md_focus", "incise_standard", ...focused.map(t => t.name)]);
	};
	const formatted = (payload: any) => {
		const data = payload.rows ?? payload.list ?? payload.frontmatter;
		return { content: [{ type: "text" as const, text: data ? JSON.stringify(data) : String(payload.description ?? payload.text ?? "") }], details: payload };
	};
	function register(tool: FocusTool) {
		own.add(tool.name);
		pi.registerTool({ name: tool.name, label: tool.name, description: tool.description, parameters: tool.parameters as TSchema,
			executionMode: "sequential",
			async execute(_id, input, signal) {
				if (!enabled) throw new Error("No focus workflow is active for this request.");
				try { return formatted(await tool.execute(input, signal)); }
				finally { activate(); }
			} });
	}
	const focusSchema = engine.focusTool(process.cwd());
	pi.registerTool({ name: "md_focus", label: "md_focus", description: focusSchema.description, parameters: focusSchema.parameters as TSchema,
		executionMode: "sequential",
		async execute(_id, input, signal, _onUpdate, ctx) {
			if (!enabled) throw new Error("No focus workflow is active for this request.");
			standard = false;
			try { return formatted(await engine.focusTool(ctx.cwd).execute(input, signal)); }
			finally { activate(); }
		} });
	pi.registerTool({ name: "incise_standard", label: "incise_standard", description: "Restore the standard Incise and native tools for a requested operation not represented by the focused tools, such as prose corrections or new-document creation. Give the unsupported operation. This is not permission to replace a table, list, section or frontmatter block with raw text. md_focus remains available afterward.",
		executionMode: "sequential",
		parameters: { type: "object", properties: { reason: { type: "string" } }, required: ["reason"], additionalProperties: false } as TSchema,
		async execute(_id, input: any) {
			if (!enabled || !input || Object.keys(input).some(k => k !== "reason") || typeof input.reason !== "string" || !input.reason.trim()) throw new Error("Name the requested operation that the focus tools cannot represent.");
			engine.reset(); standard = true; activate();
			return { content: [{ type: "text", text: "Standard tools restored for the unsupported part of the original request. Use semantic Incise operations for structured content; md_focus remains available." }], details: { fallback: true, reason: input.reason } };
		} });

	// Remove our previous request's tools before the package classifies a new one.
	pi.on("before_agent_start", () => {
		engine.reset(); enabled = false; standard = false;
		const wanted = new Set([...pi.getActiveTools().filter(n => !own.has(n)), ...hidden]);
		pi.setActiveTools([...base.filter(n => wanted.delete(n)), ...wanted]);
		base = []; hidden = [];
	});
	await packaged(pi);
	pi.on("before_agent_start", event => {
		const active = pi.getActiveTools();
		if (active.some(n => ROUTES.has(n)) || !active.some(n => STANDARD.has(n))) {
			// SDK allowlists can reactivate statically registered tools when the
			// package registers a dynamic fast path. Keep that path's menu intact.
			pi.setActiveTools(active.filter(n => !own.has(n)));
			return;
		}
		base = [...active]; enabled = true; activate();
		return { systemPrompt: `${event.systemPrompt}\n\n${GUIDANCE}` };
	});
}
