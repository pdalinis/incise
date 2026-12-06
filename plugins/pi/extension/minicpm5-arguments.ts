/** Encode literal table pipes once; preserve already escaped Markdown pipes. */
export function miniCpm5TypedValue(value: unknown): boolean {
	return typeof value === "string" && (!value || value.trim() !== value || /[\r\n]|:\s|(?:^|\s)#|^[\[\]{},&*!|>'"%@`]|^[-?:]\s/.test(value) ||
		/^(?:true|false|null|~|[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?|0[xob][0-9a-f]+)$/i.test(value));
}

export function miniCpm5Arguments(name: string, input: Record<string, unknown>): Record<string, unknown> {
	const encode = (value: unknown): unknown => typeof value === "string"
		? value.replace(/(\\*)\|/g, (match, slashes: string) => slashes.length % 2 ? match : `${slashes}\\|`) : value;
	if (name === "table_update_cell" || name === "table_edit" && input.action === "update-cell") return { ...input, value: encode(input.value) };
	if (name === "table_add_row" || name === "table_edit" && input.action === "add-row") {
		const values = input.values;
		return { ...input, values: Array.isArray(values) ? values.map(encode) :
			values && typeof values === "object" ? Object.fromEntries(Object.entries(values).map(([key,value]) => [key,encode(value)])) : values };
	}
	return input;
}

export function miniCpm5RoutingPrompt(prompt: string): string {
	return prompt.replace(/\b(mark|check|uncheck)\s+only\s+(?=the\s+["“])/gi, "$1 ")
		.replace(/(\btask\s+as\s+(?:done|pending))\s+(in\s+the\s+list\s+under\b)/gi, "$1, $2")
		.replace(/,\s*not\s+the\s+(boolean|string|integer|null)(?:\s+(?:true|false|null|-?\d+))?\s*[.!]?$/i, ", not a $1.");
}

export function miniCpm5StructuralOnly(prompt: string): boolean {
	const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	const fileContext = prompt.replace(/"[^"\n]*"|“[^”\n]*”/g, " ");
	return /\b(?:frontmatter|tables?|lists?|tasks?|checkbox(?:es)?|sections?|subsections?|headings?)\b/i.test(instructions) &&
		!/\b(?:run|execute|compile)\b/i.test(instructions) &&
		!/\.(?:py|tsx?|jsx?|rs|go|java|json|ya?ml|toml|sh|cpp|c|h)\b/i.test(fileContext);
}

/** Withhold destructive alternatives unless the user actually requested them. */
export function miniCpm5ActionNames(prompt: string, names: readonly string[]): string[] {
	const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	return names.filter(name => {
		if (["list_remove_item", "table_delete_row", "section_delete", "frontmatter_delete"].includes(name)) return /\b(?:remove|delete|drop|erase|clear|discard|omit|strip)\b|\btake\b[^.!?\n]{0,160}\bout\b/i.test(instructions);
		if (name === "table_realign") return /\b(?:realign|repad|align)\b/i.test(instructions);
		if (name === "section_replace_body") return /\b(?:replace|rewrite)\b/i.test(instructions);
		if (/\b(?:mark|check|uncheck)\b/i.test(instructions) && /\b(?:done|pending|checked|unchecked)\b/i.test(instructions) && !/\b(?:add|append|insert|remove|delete)\b/i.test(instructions) && name.startsWith("list_")) return name === "list_set_checked";
		return true;
	});
}

/** Keep an explicitly requested child body out of a newly inserted parent. */
export function miniCpm5InsertRefusal(prompt: string, args: Record<string, unknown>): string | undefined {
	const request = /\bGive it an? ([A-Za-z][A-Za-z0-9 _-]{0,80}) subsection containing the line "([^"\r\n]+)"[.!]?$/i.exec(prompt.trim());
	if (!request || /"/.test(prompt.slice(0, request.index)) || typeof args.body !== "string") return;
	if (args.new_heading !== request[1] && args.body.trim()) return "The requested line belongs to the child subsection. Insert its parent with body=\"\", then insert the named child under that new parent. This call was not executed.";
	if (args.new_heading === request[1] && args.body !== request[2]) return `Use the exact requested child body: ${JSON.stringify(request[2])}. This call was not executed.`;
}
