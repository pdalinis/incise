/** A complete literal release-and-child request, resolved against actual headings. */
export function miniCpm5Release(prompt: string): { heading: string; anchor: string; child: string; body: string } | undefined {
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^(?:add|create)\s+a\s+new\s+release\s+section\s+for\s+version\s+([A-Za-z0-9][A-Za-z0-9.+-]*),\s+dated\s+(\d{4}-\d{2}-\d{2}),\s+immediately\s+above\s+the\s+(\[[A-Za-z0-9.+-]+\])\s+release\.\s+Give\s+it\s+an?\s+([A-Za-z][A-Za-z0-9 _-]{0,80})\s+subsection\s+containing\s+the\s+line\s+"([^"\r\n]+)"[.!]?$/i.exec(text);
	if (!match || match[4] !== match[4].trim() || match[5] !== match[5].trim() || /^\s*#{1,6}(?:\s|$)/.test(match[5])) return;
	return { heading: `[${match[1]}] - ${match[2]}`, anchor: match[3], child: match[4], body: match[5] };
}

export function bindMiniCpm5Release(request: NonNullable<ReturnType<typeof miniCpm5Release>>, entries: readonly { path: string; heading: string }[]) {
	const anchors = entries.filter(entry => entry.heading === request.anchor || entry.heading.startsWith(request.anchor + " - "));
	if (anchors.length !== 1) return;
	const anchor = anchors[0].path, parts = anchor.split(" > "); parts.pop();
	const parent = [...parts, request.heading].join(" > ");
	if (entries.some(entry => entry.path === parent)) return;
	return { parent, operations: [
		{ operation: "section-insert", arguments: { section: anchor, position: "before", heading: request.heading } },
		{ operation: "section-insert", arguments: { section: parent, position: "last-child", heading: request.child, text: request.body } },
	] };
}
