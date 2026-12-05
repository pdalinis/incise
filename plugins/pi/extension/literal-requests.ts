/** Literal atomic requests only. Addresses are resolved separately by real Incise readers. */
export type LiteralRequest =
	| { kind: "append"; section: string; text: string; requiredChild?: string }
	| { kind: "insert-child"; section: string; heading: string; position: "first-child" | "last-child"; body: string }
	| { kind: "set-level"; section: string; level: number; requiredDescendant?: string; direction?: "up" }
	| { kind: "rename"; section: string; heading: string }
	| { kind: "add-item"; list: string; text: string; after: string; before?: string }
	| { kind: "remove-task"; list: string; item: string }
	| { kind: "remove-item"; list: string; item: string }
	| { kind: "set-checked"; list: string; item: string; checked: boolean; preserveList?: string };

function title(value: string): string | undefined {
	const trimmed = value.trim();
	const name = /^(?:"([^"\r\n]+)"|“([^”\r\n]+)”)$/.exec(trimmed);
	const plain = name ? name[1] ?? name[2] : trimmed;
	if (!name && /[.!?;]/.test(plain)) return;
	return plain && plain.length <= 240 && !/["“”\r\n]/.test(plain) ? plain : undefined;
}

export function literalRequest(prompt: string): LiteralRequest | undefined {
	// Never discard another paragraph: it might contain an earlier requested step.
	if (/[\r\n]/.test(prompt.trim())) return;
	const request = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const task = literalTaskRequest(request);
	if (task) return task;
	const rename = clarifyingRename(prompt);
	if (rename) return rename;
	const conditional = conditionalAppend(prompt);
	if (conditional) return conditional;
	let match = /^append\s+(?:this\s+(?:exact\s+)?(?:sentence|line|text)\s+)?to\s+(.+?):\s*"([^"\r\n]+)"\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]);
		if (section && match[2] === match[2].trim()) return { kind: "append", section, text: match[2] };
	}
	match = /^move\s+(.+?)\s+up\s+to\s+heading\s+level\s+([1-6]),\s*moving\s+its\s+(.+?)\s+subsection\s+together\s+with\s+it\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]), requiredDescendant = title(match[3]);
		if (section && requiredDescendant && [match[1], match[3]].every(name => /^["“]/.test(name.trim()) ||
			(!/[,:]/.test(name) && !/\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b/i.test(name)))) {
			return { kind: "set-level", section, level: Number(match[2]), requiredDescendant, direction: "up" };
		}
		return;
	}
	match = /^(?:make|set)\s+(.+?)\s+(?:to\s+)?(?:a\s+)?level-([1-6])\s+heading(?:,\s*(?:retaining|keeping)\s+(?:its|the)\s+text)?\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]);
		if (section) return { kind: "set-level", section, level: Number(match[2]) };
	}
	match = /^under\s+(.+?),\s*(?:create|add|insert)\s+(?:a\s+)?(first|last|final)\s+(?:child\s+(?:section|heading)|subsection)\s+(?:called|named)\s+"([^"\r\n]+)"\s+(?:containing(?:\s+only)?|with\s+(?:the\s+)?(?:body|text))\s+"([^"\r\n]*)"\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]);
		if (section && title(match[3]) === match[3] && (/^["“]/.test(match[1].trim()) ||
			(!/[,:]/.test(match[1]) && !/\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b/i.test(match[1])))) {
			return { kind: "insert-child", section, heading: match[3],
				position: match[2].toLowerCase() === "first" ? "first-child" : "last-child", body: match[4] };
		}
		return;
	}
	match = /^(?:create|add|insert)\s+(?:a\s+)?(first|last|final)\s+(?:child\s+(?:section|heading)|subsection)\s+(?:called|named)\s+"([^"\r\n]+)"\s+(?:inside|under|within)\s+(.+?),\s*(?:containing(?:\s+only)?|with\s+(?:the\s+)?(?:body|text))\s+"([^"\r\n]*)"\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[3]);
		if (section && title(match[2]) === match[2]) return { kind: "insert-child", section,
			heading: match[2], position: match[1].toLowerCase() === "first" ? "first-child" : "last-child", body: match[4] };
	}
	match = /^under\s+(.+?),\s*(?:insert|add)\s+"([^"\r\n]+)"\s+(?:(?:immediately|directly)\s+)?after\s+"([^"\r\n]+)"(?:\s+at\s+the\s+same\s+(?:indentation|depth))?\s*[.!]?$/i.exec(request);
	if (match) {
		const list = title(match[1]);
		if (list && match[2] === match[2].trim() && match[3] === match[3].trim()) {
			return { kind: "add-item", list, text: match[2], after: match[3] };
		}
	}
	match = /^mark\s+"([^"\r\n]+)"\s+(?:as\s+)?(done|complete|completed|pending|checked|unchecked)\s+in\s+(.+?)(?:\.\s*(?:keep|preserve)\s+the\s+(?:nesting|hierarchy))?\s*[.!]?$/i.exec(request);
	if (match) {
		if (!match[3].trim().startsWith('"') &&
			/\b(?:if|unless|then|and|also|before|after|when|wait|ask|except)\b/i.test(match[3])) return;
		const list = title(match[3]);
		if (list && match[1] === match[1].trim()) return { kind: "set-checked", list, item: match[1],
			checked: !["pending", "unchecked"].includes(match[2].toLowerCase()) };
	}
	return undefined;
}

/** Complete task requests only; unquoted names cannot absorb another clause. */
function literalTaskRequest(request: string): Extract<LiteralRequest, { kind: "set-checked" | "remove-task" | "remove-item" | "add-item" }> | undefined {
	const name = (raw: string): string | undefined => {
		const value = title(raw);
		if (!value || (!/^["“]/.test(raw.trim()) && (/[,:]/.test(raw) ||
			/\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b/i.test(raw)))) return;
		return value;
	};
	let match = /^(?:delete|remove|drop)\s+(.+?)\s+from\s+(.+?)\s+while\s+(?:keeping|preserving)\s+the\s+other\s+(?:ordered\s+)?items\s+in\s+order\s*[.!]?$/i.exec(request);
	if (match) {
		const item = name(match[1]), list = name(match[2]);
		if (item && list && item === item.trim() && list === list.trim()) return { kind: "remove-item", list, item };
		return;
	}
	match = /^in\s+(.+?),\s*(?:place|insert|add)\s+"([^"\r\n]+)"\s+after\s+(.+?)\s+and\s+before\s+(.+?)\s*[.!]?$/i.exec(request);
	if (match) {
		const list = name(match[1]), after = name(match[3]), before = name(match[4]);
		if (!list || !after || !before || match[2] !== match[2].trim()) return;
		return { kind: "add-item", list, text: match[2], after, before };
	}
	match = /^make\s+"([^"\r\n]+)"\s+(checked|unchecked)\s+(?:under|in)\s+(.+?);\s*leave\s+(?:the\s+)?(.+?)\s+list\s+alone\s*[.!]?$/i.exec(request);
	if (match) {
		const list = name(match[3]), preserveList = name(match[4]);
		if (match[1] !== match[1].trim() || !list || !preserveList) return;
		return { kind: "set-checked", list, item: match[1], checked: match[2].toLowerCase() === "checked", preserveList };
	}
	match = /^(?:change|set)\s+(.+?)\s+(?:back\s+)?to\s+(checked|unchecked)\s+in\s+(.+?)(?:,\s*keeping\s+every\s+task\s+in\s+its\s+current\s+position)?\s*[.!]?$/i.exec(request);
	if (match) {
		const item = name(match[1]), list = name(match[3]);
		if (item && list) return { kind: "set-checked", list, item, checked: match[2].toLowerCase() === "checked" };
		return;
	}
	match = /^(?:delete|remove|drop)\s+(?:the\s+)?(.+?)\s+task\s+only\.\s*(?:keep|preserve)\s+(?:the\s+)?rest\s+of\s+(.+?)\s*[.!]?$/i.exec(request);
	if (match) {
		const item = name(match[1]), list = name(match[2]);
		if (item && list) return { kind: "remove-task", list, item };
	}
}

/** The entire rename and ambiguity instruction must be owned before narrowing. */
export function clarifyingRename(prompt: string): Extract<LiteralRequest, { kind: "rename" }> | undefined {
	const request = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const repeated = !/[\r\n]/.test(request) && /^rename\s+(?:the\s+)?(.+?)(?:\s+(?:section|heading))?\s+to\s+"([^"\r\n]+)"\.\s*if\s+multiple\s+(?:sections|headings)\s+match\s+(.+?),\s*ask\s+(?:me\s+)?which\s+full\s+heading\s+path\s+I\s+mean\s+and\s+wait\s+without\s+editing\s*[.!]?$/i.exec(request);
	if (repeated) {
		const section = title(repeated[1]), condition = title(repeated[3]), heading = title('"' + repeated[2] + '"');
		if (section && section === condition && heading && repeated[2] === repeated[2].trim() &&
			[1, 3].every(index => /^["“]/.test(repeated[index].trim()) ||
				(!/[,:]/.test(repeated[index]) && !/\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b/i.test(repeated[index])))) {
			return { kind: "rename", section, heading };
		}
		return;
	}
	const match = /^rename\s+(?:the\s+)?(.+?)\s+(?:section|heading)\s+to\s+"([^"\r\n]+)"\.\s*if\s+more\s+than\s+one\s+(?:section|heading)\s+matches,\s*ask\s+me\s+which\s+one;\s*do\s+not\s+guess\s*[.!]?$/i.exec(request);
	if (!match) return;
	const section = title(match[1]), heading = title('"' + match[2] + '"');
	if (section && heading) return { kind: "rename", section, heading };
}

/** A single positive heading predicate, its literal append and an optional no-edit else. */
export function conditionalAppend(prompt: string): Extract<LiteralRequest, { kind: "append" }> | undefined {
	const request = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^if\s+(?:a|the)\s+heading\s+(?:named\s+)?["“]([^"”\r\n]+)["”]\s+exists,\s*append\s+["“]([^"”\r\n]+)["”]\s+to\s+(?:it|(?:that|the)\s+(?:heading|section))\s*\.(?:\s*otherwise\s+(?:report\s+that\s+it\s+is\s+absent\s+and\s+make\s+no\s+changes|leave\s+(?:the\s+file\s+)?unchanged)\s*\.)?$/i.exec(request);
	if (match && title('"' + match[1] + '"') === match[1] && match[2] === match[2].trim()) {
		return { kind: "append", section: match[1], text: match[2] };
	}
	if (/[\r\n]/.test(request)) return;
	const child = /^(?:only\s+)?if\s+(.+?)\s+(?:still\s+)?contains\s+(?:a|the)\s+(.+?)\s+child,\s*append\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+(.+?)[’']s\s+own\s+body\.\s*otherwise\s+leave\s+(?:everything\s+alone|(?:the\s+)?file\s+unchanged)\s*[.!]?$/i.exec(request);
	if (!child) return;
	const section = title(child[1]), requiredChild = title(child[2]), owner = title(child[4]);
	if (!section || !requiredChild || owner !== section || requiredChild.includes(">") ||
		section.split(">").some(part => !part.trim()) || [1, 2, 4].some(index =>
			!/^["“]/.test(child[index]) && (/[,:?]/.test(child[index]) ||
			/\b(?:if|unless|then|and|also|before|after|when|wait|ask|not)\b/i.test(child[index])))) return;
	let text: unknown;
	try { text = JSON.parse(child[3]); } catch { return; }
	if (typeof text !== "string" || !text || text !== text.trim() || text.length > 4000 || /[\r\n]/.test(text)) return;
	return { kind: "append", section, text, requiredChild };
}
