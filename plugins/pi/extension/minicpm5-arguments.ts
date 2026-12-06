/** Encode literal table pipes once; preserve already escaped Markdown pipes. */
export function miniCpm5TypedValue(value: unknown): boolean {
	return typeof value === "string" && (!value || value.trim() !== value || /[\r\n]|:\s|(?:^|\s)#|^[\[\]{},&*!|>'"%@`]|^[-?:]\s/.test(value) ||
		/^(?:true|false|null|~|[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?|0[xob][0-9a-f]+)$/i.test(value));
}

export function miniCpm5Arguments(name: string, input: Record<string, unknown>, prompt = ""): Record<string, unknown> {
	if (name === "frontmatter_set" || name === "frontmatter_edit" && input.action === "set") {
		return { ...input, value: miniCpm5ScalarValue(prompt, input.key, input.value) };
	}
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

/** Recover only a scalar's explicit user-provided JSON type, never a different value. */
export function miniCpm5ScalarValue(prompt: string, key: unknown, value: unknown): unknown {
	const assignments = miniCpm5Assignments(prompt);
	if (typeof key !== "string" || !Object.hasOwn(assignments, key)) return value;
	const expected = assignments[key];
	if (Object.is(value, expected) || typeof value === "string" && value === JSON.stringify(expected) ||
		typeof expected === "string" && JSON.stringify(value) === expected) return expected;
	return value;
}

export function miniCpm5ProseOnly(prompt: string): boolean {
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	return /^In the existing [^.!?;\r\n]+ paragraph, replace only [^\r\n]+ with [^\r\n]+, preserving everything else\.[ \t]*$/i.test(text);
}

export function miniCpm5ReadCompletion(schema: { parameters: Record<string, unknown> } | undefined, additionalSteps: boolean, prompt: string): boolean {
	const parameters = schema?.parameters, properties = parameters?.properties;
	const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	return !additionalSteps && !/\b(?:explain|why|summari[sz]e|calculate|compare)\b/i.test(instructions) &&
		parameters?.type === "object" && properties !== null && typeof properties === "object" && !Array.isArray(properties) &&
		Object.keys(properties).length === 0 && parameters.additionalProperties === false &&
		(parameters.required === undefined || Array.isArray(parameters.required) && parameters.required.length === 0);
}

export function miniCpm5RoutingPrompt(prompt: string): string {
	let text = prompt.replace(/^in\s+(`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*:\s*/i, "In $1, ");
	const outside = (pattern: RegExp, replacement: string) => {
		const input = text;
		text = text.replace(pattern, (match, ...args: unknown[]) => instructionAt(input, args.at(-2) as number)
			? replacement.replace(/\$(\d+)/g, (_, group: string) => String(args[Number(group)-1] ?? "")) : match);
	};
	outside(/\b(mark|check|uncheck)\s+only\s+(?=the\s+["“])/gi, "$1 ");
	outside(/(\bfrontmatter\s+`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)\s+(?:flag|key|value)\s+(?=to\b)/gi, "$1 ");
	outside(/(\btask\s+as\s+(?:done|pending))\s+(in\s+the\s+list\s+under\b)/gi, "$1, $2");
	outside(/,\s*not\s+the\s+(boolean|string|integer|null)(?:\s+(?:true|false|null|-?\d+))?\s*[.!]?$/i, ", not a $1.");
	outside(/(\badd\s+the\s+sentence\s+"(?:[^"\\\r\n]|\\.)*"\s+to\s+the\s+"(?:[^"\\\r\n]|\\.)*"\s+section),\s*(?:preserving|keeping)\s+(?:its|the)\s+existing\s+paragraphs(?:\s+(?:intact|unchanged))?[.!]?\s*$/i, "$1.");
	return text;
}

/** A later structural family must wait for an explicitly ordered first edit. */
export function miniCpm5FirstFamily(prompt: string): string | undefined {
	const text = miniCpm5RoutingPrompt(prompt).replace(/^in\s+(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*,\s*/i, "");
	const split = [...text.matchAll(/\.\s+Then\s+/gi)].find(match => instructionAt(text, match.index));
	if (!split) return;
	const first = text.slice(0, split.index).replace(/^(?:First\s+)?/i, "").replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	if (!/^(?:append|add|set|change|update|mark|check|uncheck|remove|delete)\b/i.test(first)) return;
	const families = [
		["frontmatter", /\bfrontmatter\b/i], ["table", /\btable\b/i], ["list", /\b(?:list|task|checkbox)\b/i],
		["section", /\b(?:section|heading)\b/i],
	] as const;
	const found = families.filter(([, pattern]) => pattern.test(first)).map(([name]) => name);
	if (found.length === 1) return found[0];
	if (!found.length && /^append\s+to\s+\S/i.test(first.trim())) return "section";
}

export function miniCpm5StructuralOnly(prompt: string): boolean {
	const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	const fileContext = prompt.replace(/"[^"\n]*"|“[^”\n]*”/g, " ");
	return (/\b(?:frontmatter|tables?|lists?|tasks?|checkbox(?:es)?|sections?|subsections?|headings?)\b/i.test(instructions) || miniCpm5FirstFamily(prompt) !== undefined) &&
		!/\b(?:run|execute|compile)\b/i.test(instructions) &&
		!/\.(?:py|tsx?|jsx?|rs|go|java|json|ya?ml|toml|sh|cpp|c|h)\b/i.test(fileContext);
}

function instructionAt(text: string, index: number): boolean {
	let quote = "", escaped = false;
	for (const char of text.slice(0, index)) {
		if (escaped) { escaped = false; continue; }
		if (quote && char === "\\") { escaped = true; continue; }
		if (quote) { if (char === quote) quote = ""; }
		else if (char === '"' || char === "`") quote = char;
		else if (char === "“") quote = "”";
	}
	return !quote;
}

/** Explicit typed clauses constrain values even inside a larger request. */
export function miniCpm5Assignments(prompt: string): Record<string, unknown> {
	const text = miniCpm5RoutingPrompt(prompt), result: Record<string, unknown> = Object.create(null), duplicates = new Set<string>();
	if (![...text.matchAll(/\bfrontmatter\b/gi)].some(match => instructionAt(text, match.index))) return result;
	const clause = /\b(?:set|update|change|and|then)\s+(?:the\s+)?(?:frontmatter\s+)?(?:key\s+)?(`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)\s+to\s+(?:the\s+)?(string|integer|boolean|null)(?:\s+("(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9]\d*)))?(?=\s*(?:[.!?,;]|and\b|then\b|$))/gi;
	for (const match of text.matchAll(clause)) {
		if (!instructionAt(text, match.index)) continue;
		const key = match[1].replace(/^`|`$/g, "");
		let value: unknown;
		try { value = match[2].toLowerCase() === "null" && match[3] === undefined ? null : JSON.parse(match[3]); } catch { continue; }
		const kind = match[2].toLowerCase();
		if (kind === "integer" ? typeof value !== "number" || !Number.isSafeInteger(value) : kind === "null" ? value !== null : typeof value !== kind) continue;
		if (Object.hasOwn(result, key)) { duplicates.add(key); continue; }
		result[key] = value;
	}
	for (const key of duplicates) delete result[key];
	return result;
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
	if (typeof args.new_heading === "string" && typeof args.position === "string" && ["before", "after"].includes(args.position)) {
		const escaped = args.new_heading.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
		if (new RegExp(`\\b(?:a|an)\\s+${escaped}\\s+subsection\\b`, "i").test(prompt)) return "The user requested this heading as a subsection. Use first-child or last-child of the requested parent; before/after create siblings. This call was not executed.";
	}
	const request = /\bGive it an? ([A-Za-z][A-Za-z0-9 _-]{0,80}) subsection containing the line "([^"\r\n]+)"[.!]?$/i.exec(prompt.trim());
	if (!request || /"/.test(prompt.slice(0, request.index)) || typeof args.body !== "string") return;
	if (args.new_heading !== request[1] && args.body.trim()) return "The requested line belongs to the child subsection. Insert its parent with body=\"\", then insert the named child under that new parent. This call was not executed.";
	if (args.new_heading === request[1] && args.body !== request[2]) return `Use the exact requested child body: ${JSON.stringify(request[2])}. This call was not executed.`;
}

/** Native refusal remedies must name tools actually present in this turn. */
export function miniCpm5ActiveRemedy(family: string, names: readonly string[]): string {
	const tools = names.filter(name => name.startsWith(family + "_") && !name.endsWith("_get"));
	return `This change edits Markdown structure. Use ${tools.length ? tools.join(", ") : "the currently advertised Incise structural tools"} for this ${family} change. This native call was not executed.`;
}

export function miniCpm5CodeFiles(prompt: string): boolean {
	return /\.(?:py|tsx?|jsx?|rs|go|java|json|ya?ml|toml|sh|cpp|c|h)\b/i.test(prompt.replace(/"[^"\n]*"|“[^”\n]*”/g, " "));
}

export const MINICPM5_CODE_PATH_GUIDANCE = "All relative file paths resolve from the current project working directory. Referencing a Markdown file does not change that directory; code-file paths are not relative to the Markdown file's folder.";
