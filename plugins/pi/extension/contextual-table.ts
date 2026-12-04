import { resolve } from "node:path";
import { extractMarkdownPath } from "./minicpm-list.ts";
import { policyAllowsTool, policyToolRefusal, senseNovaRequestPolicy } from "./request-policy.ts";

export interface ContextualTableRequest {
	previousPrompt: string;
	path: string;
	row: string;
	status: string;
	owner: string;
}

/** Read target context from the last genuine user turn, never assistant prose. */
export function contextualTableRequest(prompt: string, branch: readonly unknown[], cwd: string): ContextualTableRequest | undefined {
	if (Buffer.byteLength(prompt, "utf8") > 4096 || branch.length > 512) return;
	const token = '(?:"[^"\\r\\n]{1,240}"|“[^”\\r\\n]{1,240}”|`[^`\\r\\n]{1,240}`|[\\p{L}\\p{N}_-]{1,80})';
	const match = new RegExp(`^\\s*in\\s+(?:that|this)\\s+table,\\s*mark\\s+(${token})\\s+(${token})\\s+and\\s+change\\s+its\\s+owner\\s+to\\s+(${token})[.!]?(?:\\s+(?:preserve|keep)\\s+(?:every|all)\\s+other\\s+cells?(?:\\s+and\\s+documents?)?(?:\\s+unchanged)?[.!]?)?\\s*$`, "iu").exec(prompt);
	if (!match) return;
	const values = match.slice(1).map(text => /^["“`]/.test(text) ? text.slice(1, -1) : text);
	if (values.some(text => !text || text !== text.trim() || /[\u0000-\u001f\u007f]/.test(text))) return;
	const messages: Record<string, any>[] = [];
	for (let i = branch.length - 1; i >= 0; i--) {
		const entry = branch[i] as Record<string, any> | null;
		if (!entry || typeof entry !== "object") return;
		if (["compaction", "branch_summary", "custom_message", "context_edit"].includes(entry.type)) return;
		if (entry.type !== "message") continue;
		const message = entry.message;
		if (!message || typeof message !== "object") return;
		if (message.role === "system") continue;
		messages.unshift(message);
		if (message.role === "user") break;
		if (messages.length > 32) return;
	}
	const user = messages[0], final = messages.at(-1);
	if (!user || user.role !== "user" || !Array.isArray(user.content) || user.content.length !== 1 ||
		user.content[0]?.type !== "text" || typeof user.content[0].text !== "string") return;
	const previous = user.content[0].text;
	if (Buffer.byteLength(previous, "utf8") > 16384) return;
	const policy = senseNovaRequestPolicy(previous);
	if (!policy || policy.mode !== "read-only" || policy.approvalRequired || policy.headingCondition || policy.listInspection) return;
	const instructions = previous.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	if (!/\btable\b/i.test(instructions)) return;
	if (/\b(?:ask(?:\s+me)?\s+(?:which|to\s+clarify)|do\s+not\s+guess|don't\s+guess)\b/i.test(instructions)) return;
	const found = extractMarkdownPath(previous);
	const paths = [...previous.matchAll(/`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md\b/gi)]
		.map(value => resolve(cwd, value[0].replace(/^@/, "").replace(/^`|`$/g, "")));
	if (!found || !paths.length || new Set(paths).size !== 1 || paths[0] !== resolve(cwd, found)) return;
	if (!final || final.role !== "assistant" || final.stopReason !== "stop" ||
		!Array.isArray(final.content) || !final.content.length || final.content.some((part: any) => part?.type !== "text" || typeof part.text !== "string")) return;
	const calls = new Map<string, { name: string; shellAllowed: boolean }>();
	const completed = new Set<string>();
	let actualRead = false;
	for (const message of messages.slice(1)) {
		if (!Array.isArray(message.content)) return;
		if (message.role === "assistant") {
			for (const part of message.content) {
				if (part?.type === "text" && typeof part.text === "string") continue;
				if (part?.type !== "toolCall" || !["read", "grep", "md_tables", "table_get", "bash"].includes(part.name) ||
					typeof part.id !== "string" || calls.has(part.id) || !part.arguments || typeof part.arguments !== "object" ||
					Array.isArray(part.arguments)) return;
				if (part.name === "bash") {
					if (typeof part.arguments.command !== "string") return;
				} else if (typeof part.arguments.path !== "string" || resolve(cwd, part.arguments.path) !== paths[0]) return;
				calls.set(part.id, { name: part.name, shellAllowed: part.name === "bash" && policyAllowsTool("bash", part.arguments) });
			}
		} else if (message.role === "toolResult") {
			const call = calls.get(message.toolCallId);
			if (!call || completed.has(message.toolCallId) || message.toolName !== call.name ||
				message.content.some((part: any) => part?.type !== "text" || typeof part.text !== "string")) return;
			const refusedShell = call.name === "bash" && !call.shellAllowed && message.isError === true &&
				message.content.length === 1 && message.content[0].text === policyToolRefusal(policy);
			if (!refusedShell && (message.isError !== false || message.details?.error || message.details?.success === false ||
				(call.name === "bash" && !call.shellAllowed))) return;
			// Only the exact native pre-execution veto is tolerated. It supplies no
			// file observation, and a separate successful target read is still required.
			completed.add(message.toolCallId);
			if (call.name === "read" || call.name === "table_get") actualRead = true;
		} else return;
	}
	if (!actualRead || calls.size !== completed.size) return;
	return { previousPrompt: previous, path: paths[0], row: values[0], status: values[1], owner: values[2] };
}
