import { MELLUM_ACTION_NAMES } from "./mellum-tools.ts";

/** A compatibility hint; stale guards remain necessary when a server ignores it. */
export function mellumSerialRequest(payload: unknown): Record<string,unknown> | undefined {
	if (!payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string,unknown>;
	if (request.parallel_tool_calls !== undefined || !Array.isArray(request.tools) || !request.tools.length) return;
	return {...request,parallel_tool_calls:false};
}
import type { Family } from "./markdown-guard.ts";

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
