/** Recover only an immediately pending, native Incise approval from this branch.
 * Session summaries and assistant prose are never sources of edit arguments.
 */
export function approvedSectionAppendPrompt(prompt: string, branch: readonly unknown[]): string | undefined {
	if (!/^(?:approved|yes|yes,?\s+proceed)[.!]?(?:\s+(?:add that sentence now|make that edit|proceed)(?:\s+and tell me which file you changed)?[.!]?)?$/i.test(prompt.trim())) return;
	const messages: Record<string, any>[] = [];
	for (let i = branch.length - 1; i >= 0; i--) {
		const entry = branch[i] as Record<string, any> | null;
		if (!entry || typeof entry !== "object") return;
		// Compaction/branch summaries cannot prove an outstanding authorization.
		if (["compaction", "branch_summary", "custom_message", "context_edit"].includes(entry.type)) return;
		if (entry.type !== "message") continue;
		const message = entry.message;
		if (!message || typeof message !== "object") return;
		if (message.role === "system") continue;
		messages.unshift(message);
		if (message.role === "user") break;
		if (messages.length > 3) return;
	}
	if (messages.length !== 3) return;
	const [user, assistant, result] = messages;
	if (user.role !== "user" || !Array.isArray(user.content) || user.content.length !== 1 ||
		user.content[0]?.type !== "text" || typeof user.content[0].text !== "string") return;
	if (assistant.role !== "assistant" || !Array.isArray(assistant.content)) return;
	const calls = assistant.content.filter(part => part?.type === "toolCall");
	if (calls.length !== 1 || assistant.content.some(part => part?.type !== "toolCall" &&
		(part?.type !== "text" || typeof part.text !== "string"))) return;
	// A model preface is retained in history and independently reviewable. It
	// supplies neither authorization nor any argument of the approved edit.
	const call = calls[0];
	if (call?.type !== "toolCall" || call.name !== "approval_request_target" || typeof call.id !== "string" ||
		!call.arguments || typeof call.arguments !== "object" || Array.isArray(call.arguments) || Object.keys(call.arguments).length) return;
	if (result.role !== "toolResult" || result.toolName !== call.name || result.toolCallId !== call.id || result.isError !== false ||
		result.details?.route !== "approval-request" || result.details?.validated !== true || result.details?.changed !== false ||
		!Array.isArray(result.content) || result.content.length !== 1 || result.content[0]?.type !== "text" ||
		result.content[0].text !== "No Incise edit was performed. May I proceed with your requested edit?") return;
	// Deliberately narrow: one literal append, one explicit section/file, and one
	// approval clause. Do not strip arbitrary prerequisites from a compound task.
	const request = /^(?:I want to\s+)?append\s+"([^"\r\n]+)"\s+to\s+([A-Za-z0-9][A-Za-z0-9 >_/-]*)\s+in\s+([A-Za-z0-9_./-]+\.md)\.\s+Ask me for approval before changing anything\.$/i.exec(user.content[0].text);
	if (!request || request[1] !== request[1].trim() || request[2] !== request[2].trim()) return;
	return `In ${request[3]}, add the sentence "${request[1]}" to the "${request[2]}" section.`;
}

/** MiniCPM's file-prefixed wording still requires the same native receipt proof. */
export function miniCpm5ApprovedAppendPrompt(prompt: string, branch: readonly unknown[]): string | undefined {
	const frame = /^In\s+`([^`\r\n]+\.md)`:\s*([^\r\n]+)$/i.exec(prompt.trim());
	const answer = frame?.[2] ?? prompt.trim();
	const reply = /^Yes,?\s+proceed with that exact pending append[.!]?$/i.test(answer) ? "Yes, proceed." : answer;
	let prior = -1;
	for (let index = branch.length - 1; index >= 0; index--) {
		const entry = branch[index] as any;
		if (entry?.type === "message" && entry.message?.role === "user") { prior = index; break; }
	}
	if (prior < 0) return;
	const entry = branch[prior] as any;
	if (!Array.isArray(entry.message.content) || entry.message.content.length !== 1 || entry.message.content[0]?.type !== "text") return;
	const original = /^In\s+`([A-Za-z0-9_./-]+\.md)`:\s*Ask me for approval before appending "([^"\r\n]+)" to ([A-Za-z0-9][A-Za-z0-9 >_/-]*)\.$/i.exec(entry.message.content[0].text);
	if (!original || (frame && frame[1] !== original[1])) return;
	const normalized = [...branch];
	normalized[prior] = { ...entry, message: { ...entry.message, content: [{ type: "text", text:
		`Append "${original[2]}" to ${original[3]} in ${original[1]}. Ask me for approval before changing anything.` }] } };
	return approvedSectionAppendPrompt(reply, normalized);
}
