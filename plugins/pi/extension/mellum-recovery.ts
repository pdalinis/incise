import { MELLUM_ACTION_NAMES } from "./mellum-tools.ts";

/** A compatibility hint; stale guards remain necessary when a server ignores it. */
export function mellumSerialRequest(payload: unknown): Record<string,unknown> | undefined {
	if (!payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string,unknown>;
	if (request.parallel_tool_calls !== undefined || !Array.isArray(request.tools) || !request.tools.length) return;
	return {...request,parallel_tool_calls:false};
}
import { changedFamily, type Family } from "./markdown-guard.ts";

/** A structural fragment needs semantic recovery even when its locator is absent. */
export function mellumFragmentFamily(tool: string, args: Record<string,unknown>): Family | undefined {
	const path = args.path ?? args.file_path;
	if (typeof path !== "string" || !/\.(?:md|markdown)$/i.test(path) || !["edit","patch"].includes(tool)) return;
	const edits = tool === "edit" ? args.edits : [{oldText:args.old_string,newText:args.new_string}];
	if (!Array.isArray(edits)) return;
	for (const edit of edits) {
		if (!edit || typeof edit.oldText !== "string" || !edit.oldText || typeof edit.newText !== "string") continue;
		const family = changedFamily(edit.oldText,edit.newText);
		if (family) return family;
	}
}

/** Choose only a complete, hash-bound host write supplied by the route controller. */
export function mellumPreparedRequest(binding: string | undefined, payload: unknown): Record<string, unknown> | undefined {
	if (!binding || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	if (!Array.isArray(request.messages) || !Array.isArray(request.tools)) return;
	const matches = request.tools.filter(tool => tool?.type === "function" && tool.function?.name === binding);
	const schema = matches.length === 1 ? matches[0].function.parameters : undefined;
	if (!schema || schema.type !== "object" || !schema.properties || typeof schema.properties !== "object" || Array.isArray(schema.properties) ||
		Object.keys(schema.properties).length || schema.additionalProperties !== false ||
		(schema.required !== undefined && (!Array.isArray(schema.required) || schema.required.length))) return;
	return { ...request, tool_choice: { type: "function", function: { name: binding } } };
}

/** One corrective tool selection after an authorized generic edit was refused.
 * This selects a declared operation family; it supplies no edit arguments and
 * makes no completion claim. Explicit caller choices always take precedence.
 */
export function mellumRecoveryRequest(payload: unknown, family: Family): Record<string, unknown> | undefined {
	if (!payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	const name = `${family}_edit`;
	if (!Array.isArray(request.tools)) return;
	if (request.tools.some(tool => tool?.type === "function" && tool.function?.name === name))
		return { ...request, tool_choice: { type: "function", function: { name } } };
	const names = MELLUM_ACTION_NAMES.filter(name => name.startsWith(family+"_"));
	const tools = request.tools.filter(tool => tool?.type === "function" && names.includes(tool.function?.name));
	if (!tools.length) return;
	return { ...request, tools, tool_choice: "required" };
}
