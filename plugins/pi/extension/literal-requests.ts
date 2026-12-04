/** Literal atomic requests only. Addresses are resolved separately by real Incise readers. */
export type LiteralRequest =
	| { kind: "append"; section: string; text: string }
	| { kind: "insert-child"; section: string; heading: string; position: "first-child" | "last-child"; body: string }
	| { kind: "set-level"; section: string; level: number }
	| { kind: "rename"; section: string; heading: string }
	| { kind: "add-item"; list: string; text: string; after: string }
	| { kind: "set-checked"; list: string; item: string; checked: boolean };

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
	const rename = clarifyingRename(prompt);
	if (rename) return rename;
	const conditional = conditionalAppend(prompt);
	if (conditional) return conditional;
	let match = /^append\s+(?:this\s+(?:exact\s+)?(?:sentence|line|text)\s+)?to\s+(.+?):\s*"([^"\r\n]+)"\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]);
		if (section && match[2] === match[2].trim()) return { kind: "append", section, text: match[2] };
	}
	match = /^(?:make|set)\s+(.+?)\s+(?:to\s+)?(?:a\s+)?level-([1-6])\s+heading(?:,\s*(?:retaining|keeping)\s+(?:its|the)\s+text)?\s*[.!]?$/i.exec(request);
	if (match) {
		const section = title(match[1]);
		if (section) return { kind: "set-level", section, level: Number(match[2]) };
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
	match = /^mark\s+"([^"\r\n]+)"\s+(?:as\s+)?(done|complete|completed|pending|checked|unchecked)\s+in\s+(.+?)(?:\.\s*preserve\s+the\s+nesting)?\s*[.!]?$/i.exec(request);
	if (match) {
		const list = title(match[3]);
		if (list && match[1] === match[1].trim()) return { kind: "set-checked", list, item: match[1],
			checked: !["pending", "unchecked"].includes(match[2].toLowerCase()) };
	}
	return undefined;
}

/** The entire rename and ambiguity instruction must be owned before narrowing. */
export function clarifyingRename(prompt: string): Extract<LiteralRequest, { kind: "rename" }> | undefined {
	const request = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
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
}
