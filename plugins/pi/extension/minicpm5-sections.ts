/** One complete scoped deletion with an explicitly preserved, disjoint section. */
export function miniCpm5Delete(prompt: string): { target: string; preserve: string } | undefined {
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^(?:delete|remove)\s+(?:the\s+)?(.+?)\s+section\s+under\s+(.+?),\s+including\s+everything\s+in\s+(?:that\s+section|the\s+section|it)\.\s+(?:keep|preserve)\s+(.+?)\s*[.!]?$/i.exec(text);
	if (!match) return;
	const label = (raw: string) => {
		let value = raw.trim();
		const close = ({ '"': '"', '“': '”', '`': '`' } as Record<string, string>)[value[0]];
		if (close) { if (!value.endsWith(close)) return; value = value.slice(1, -1); }
		else if (/[.!?;]|\b(?:then|also|if|unless|and|or)\b/i.test(value)) return;
		return value && value.length <= 240 && value === value.trim() && !/["“”`\r\n]/.test(value) ? value : undefined;
	};
	const child = label(match[1]), parent = label(match[2]), preserve = label(match[3]);
	return child && parent && preserve ? { target: `${parent} > ${child}`, preserve } : undefined;
}

export function bindMiniCpm5Delete(request: NonNullable<ReturnType<typeof miniCpm5Delete>>, entries: readonly { path: string }[]) {
	const resolve = (name: string) => entries.filter(entry => entry.path === name || entry.path.endsWith(" > " + name));
	const target = resolve(request.target), preserve = resolve(request.preserve);
	if (target.length !== 1 || preserve.length !== 1) return;
	const left = target[0].path, right = preserve[0].path;
	if (left === right || left.startsWith(right + " > ") || right.startsWith(left + " > ")) return;
	return { target: left, preserve: right };
}

export function miniCpm5DeleteRefusal(prompt: string, name: string, args: Record<string, unknown>): string | undefined {
	const request = miniCpm5Delete(prompt);
	if (!request || name === "section_delete_target") return;
	const native = ["edit", "write", "bash", "patch", "write_file", "terminal"].includes(name);
	const mutator = /^(?:table|list|section|frontmatter)_(?:edit|add_row|update_cell|delete_row|realign|add_item|remove_item|set_checked|append|replace_body|insert|delete|rename|set_level|set)$/.test(name);
	if (!native && !mutator) return;
	const address = args.section as { heading?: unknown; ordinal?: unknown } | string | undefined;
	const heading = typeof address === "string" ? address : address?.heading;
	const exact = typeof heading === "string" && (heading === request.target || heading.endsWith(" > " + request.target));
	if ((name === "section_delete" || name === "section_edit" && args.action === "delete") && exact &&
		(typeof address === "string" || address?.ordinal === undefined) && request.preserve !== request.target &&
		!request.preserve.startsWith(request.target + " > ") && !request.target.startsWith(request.preserve + " > ")) return;
	return `The user authorizes deletion only of ${JSON.stringify(request.target)}, preserving ${JSON.stringify(request.preserve)}. Use the exact scoped section address or the host-resolved section_delete_target; do not delete its parent or invent an ordinal. This call was not executed.`;
}
