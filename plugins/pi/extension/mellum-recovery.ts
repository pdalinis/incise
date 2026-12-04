import type { Family } from "./markdown-guard.ts";

/** One corrective tool selection after an authorized generic edit was refused.
 * This selects a declared operation family; it supplies no edit arguments and
 * makes no completion claim. Explicit caller choices always take precedence.
 */
export function mellumRecoveryRequest(payload: unknown, family: Family): Record<string, unknown> | undefined {
	if (!payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	const name = `${family}_edit`;
	if (!Array.isArray(request.tools) || !request.tools.some(tool => tool?.type === "function" && tool.function?.name === name)) return;
	return { ...request, tool_choice: { type: "function", function: { name } } };
}
