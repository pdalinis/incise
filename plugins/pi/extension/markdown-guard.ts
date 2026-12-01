// Workflow guard only: arbitrary shell programs remain outside this classifier.
export type Family = "frontmatter" | "table" | "list" | "section";

export function structure(text: string): Record<Family, unknown[]> {
	const lines = text.replace(/\r\n/g, "\n").split(/\n/);
	if (lines.at(-1) === "") lines.pop();
	if (lines.length) lines[0] = lines[0].replace(/^\uFEFF/, "");
	const result: Record<Family, unknown[]> = { frontmatter: [], table: [], list: [], section: [] };
	const skip = new Set<number>();
	const ordered = new Map<number, unknown>();
	let start = 0;
	if (["---", "+++"].includes(lines[0])) {
		let end = lines.findIndex((line, i) => i > 0 && line === lines[0]);
		if (end < 0) end = lines.length - 1;
		result.frontmatter = lines.slice(0, end + 1);
		for (let i = 0; i <= end; i++) { skip.add(i); ordered.set(i, ["frontmatter", lines[i]]); }
		start = end + 1;
	}
	let fence: string | undefined;
	for (let i = start; i < lines.length; i++) {
		const match = /^ {0,3}(`{3,}|~{3,})/.exec(lines[i]);
		if (fence || match) {
			result.section.push(["fence", lines[i]]); ordered.set(i, ["fence", lines[i]]); skip.add(i);
			if (!fence) fence = match![1];
			else if (match && match[1][0] === fence[0] && match[1].length >= fence.length) fence = undefined;
		}
	}
	const cells = (line: string) => {
		const parts = line.trim().split(/(?<!\\)\|/);
		if (!parts[0]?.trim()) parts.shift();
		if (!parts.at(-1)?.trim()) parts.pop();
		return parts;
	};
	for (let i = start; i + 1 < lines.length; i++) {
		if (skip.has(i) || skip.has(i + 1) || !(lines[i] + lines[i + 1]).includes("|")) continue;
		const parts = cells(lines[i + 1]);
		if (parts.length && parts.every(p => /^\s*:?-{3,}:?\s*$/.test(p))) {
			for (let j = i; j < lines.length && lines[j].trim() && (j <= i + 1 || lines[j].includes("|")); j++) {
				result.table.push(lines[j]); ordered.set(j, ["table", lines[j]]); skip.add(j);
			}
		}
	}
	for (let i = start; i < lines.length; i++) {
		if (skip.has(i)) continue;
		const line = lines[i];
		if (/^ {0,3}#{1,6}(?:\s|$)/.test(line)) { result.section.push(["heading", line]); ordered.set(i, ["heading", line]); }
		else if (/^\s*(?:[-+*]|\d+[.)])\s+/.test(line)) { result.list.push(line); ordered.set(i, ["list", line]); }
		else if (/^ {0,3}(?:={3,}|-{3,})\s*$/.test(line)) {
			const previous = i && lines[i - 1].trim() ? lines[i - 1] : "";
			result.section.push(["setext-or-rule", previous, line]); ordered.set(i, ["setext-or-rule", previous, line]);
		}
	}
	if (ordered.size) result.section.push(["structure-order", [...ordered].sort((a, b) => a[0] - b[0]).map(x => x[1])]);
	return result;
}

export function changedFamily(before: string, after: string): Family | undefined {
	const left = structure(before), right = structure(after);
	for (const family of ["frontmatter", "table", "list", "section"] as const) {
		if (JSON.stringify(left[family]) !== JSON.stringify(right[family])) return family;
	}
	const blocks = (value: string) => value.replace(/\r\n/g, "\n").trim().split(/\n[ \t]*\n/).filter(x => x.trim());
	if (blocks(before).length !== blocks(after).length) return "section";
	let first = 0, tail = 0;
	while (first < Math.min(before.length, after.length) && before[first] === after[first]) first++;
	while (tail < Math.min(before.length - first, after.length - first) && before[before.length - tail - 1] === after[after.length - tail - 1]) tail++;
	if ([before, after].some(value => value.slice(first, tail ? -tail : undefined).replace(/\r\n/g, "\n").includes("\n\n"))) return "section";
	return undefined;
}

export function genericChange(tool: string, args: Record<string, unknown>, before: string, exists = true, hint?: Family): Family | undefined {
	const path = args.path ?? args.file_path;
	if (typeof path !== "string" || !/\.(?:md|markdown)$/i.test(path)) return;
	if (tool === "write" || tool === "write_file") {
		const after = args.content;
		if (typeof after !== "string" || before === after) return;
		if (hint) return hint;
		if (!exists && after.split(/\r?\n/).filter(x => x.trim()).length <= 1 && !/^\s*(?:[-+*]|\d+[.)])\s+/.test(after) && !/^(?:---|\+\+\+)/.test(after)) return;
		if (Object.values(structure(before)).some(x => x.length)) return "section";
		return changedFamily(before, after);
	}
	if (tool !== "patch" && tool !== "edit") return;
	const edits = tool === "edit" ? args.edits : [{ oldText: args.old_string, newText: args.new_string }];
	if (!Array.isArray(edits)) return;
	const normalized = before.replace(/\r\n/g, "\n"), spans: [number, number, string][] = [];
	for (const edit of edits) {
		if (!edit || typeof edit.oldText !== "string" || typeof edit.newText !== "string" || !edit.oldText) return;
		const old = edit.oldText.replace(/\r\n/g, "\n"), replacement = edit.newText.replace(/\r\n/g, "\n");
		const count = normalized.split(old).length - 1;
		if (!count || (count !== 1 && !(tool === "patch" && args.replace_all))) return;
		let position = 0;
		for (let i = 0; i < count; i++) { const at = normalized.indexOf(old, position); spans.push([at, at + old.length, replacement]); position = at + old.length; }
	}
	spans.sort((a, b) => a[0] - b[0]);
	if (spans.some((span, i) => i > 0 && spans[i - 1][1] > span[0])) return;
	let after = normalized;
	for (const [start, end, value] of spans.reverse()) after = after.slice(0, start) + value + after.slice(end);
	if (normalized !== after && hint) return hint;
	return changedFamily(normalized, after);
}

export function remedy(family: Family): string {
	const reader = { frontmatter: "frontmatter_edit", table: "md_tables then table_edit", list: "md_lists then list_edit", section: "md_outline then section_edit" }[family];
	return `This change edits Markdown structure. Use ${reader} for the requested change. Generic patch/edit remains available for a narrow prose-only change inside one existing paragraph; code files are unaffected.`;
}
