import type { LiteralRequest } from "./literal-requests.ts";
import type { ListEntry, ListItem } from "./minicpm-list.ts";

export interface Snapshot<T> { hash: string; value: T }
export interface LiteralReaders {
	outline(): Promise<Snapshot<Array<{ path: string; level?: number }>> | undefined>;
	lists(): Promise<Snapshot<ListEntry[]> | undefined>;
	items(list: ListEntry): Promise<Snapshot<ListItem[]> | undefined>;
}
export interface LiteralBinding {
	operation: "section-append" | "section-insert" | "section-set-level" | "section-rename" | "list-add-item" | "list-set-checked" | "list-remove-item";
	arguments: Record<string, unknown>;
	hash: string;
	readers: string[];
	target: string;
	unchanged?: boolean;
}

function matches(path: string, suffix: string): boolean {
	const actual = path.split(">").map(part => part.trim());
	const wanted = suffix.split(">").map(part => part.trim());
	return wanted.every(Boolean) && actual.length >= wanted.length &&
		wanted.every((part, index) => actual[actual.length - wanted.length + index] === part);
}

function valid<T>(snapshot: Snapshot<T> | undefined): snapshot is Snapshot<T> {
	return snapshot !== undefined && /^[a-f0-9]{64}$/.test(snapshot.hash);
}

/** Incise outline indentation is the actual heading level, including skipped levels. */
export function parseLevelOutline(text: string): Array<{ path: string; heading: string; level: number }> | undefined {
	const stack: Array<{ heading: string; level: number }> = [], entries: Array<{ path: string; heading: string; level: number }> = [];
	for (const line of text.split(/\r?\n/)) {
		const match = /^( {2,})(.*?)\s{3}\((?:body|no body of its own)(?:, .*?)?\)$/.exec(line);
		if (!match) continue;
		const level = match[1].length / 2, heading = match[2].trim();
		if (!Number.isInteger(level) || level < 1 || level > 6 || !heading) return;
		while (stack.length && stack[stack.length - 1].level >= level) stack.pop();
		entries.push({ path: [...stack.map(entry => entry.heading), heading].join(" > "), heading, level });
		stack.push({ heading, level });
	}
	return entries;
}

/** Resolve a preservation label, allowing only an omitted generic list noun. */
export function preservedListMatches(path: string, label: string): boolean {
	const parts = (value: string) => value.split(">").map(part => part.trim().toLowerCase());
	const actual = parts(path), wanted = parts(label);
	const leaf = (value: string) => value.replace(/\s+(?:tasks|checklist|list)$/, "");
	if (!actual.every(Boolean) || !wanted.every(Boolean) || actual.length < wanted.length) return false;
	return wanted.every((part, index) => index === wanted.length - 1
		? leaf(part) === leaf(actual[actual.length - wanted.length + index])
		: part === actual[actual.length - wanted.length + index]);
}

/** Resolve only real, unique reader addresses. The executor must retain this hash guard. */
export async function bindLiteralRequest(request: LiteralRequest, readers: LiteralReaders, allowUnchanged = false): Promise<LiteralBinding | undefined> {
	if (request.kind === "append" || request.kind === "insert-child" || request.kind === "set-level" || request.kind === "rename") {
		const outline = await readers.outline();
		if (!valid(outline)) return;
		const found = outline.value.filter(entry => matches(entry.path, request.section));
		if (found.length !== 1) return;
		const section = found[0].path;
		if (request.kind === "set-level" && request.requiredDescendant) {
			const required = request.requiredDescendant;
			const descendants = outline.value.filter(entry => entry.path.startsWith(section + " > ") && matches(entry.path, required));
			const level = found[0].level;
			if (descendants.length !== 1 || typeof level !== "number" || !Number.isInteger(level) || level < 1 || level > 6 ||
				(request.direction === "up" && request.level >= level)) return;
		}
		if (request.kind === "append" && request.requiredChild &&
			!outline.value.some(entry => entry.path === section + " > " + request.requiredChild)) return;
		return { operation: request.kind === "append" ? "section-append" : request.kind === "set-level" ? "section-set-level" : request.kind === "rename" ? "section-rename" : "section-insert",
			arguments: request.kind === "append" ? { section, text: request.text } : request.kind === "set-level" ?
				{ section, level: request.level, subtree: true } : request.kind === "rename" ? { section, heading: request.heading } :
				{ section, position: request.position, heading: request.heading, body: request.body },
			hash: outline.hash, readers: ["outline"], target: section };
	}
	const summary = await readers.lists();
	if (!valid(summary)) return;
	const found = summary.value.filter(entry => matches(entry.heading, request.list));
	if (found.length !== 1) return;
	const selected = found[0];
	if (request.kind === "set-checked" && request.preserveList) {
		const protectedLists = summary.value.filter(entry => preservedListMatches(entry.heading, request.preserveList!));
		if (protectedLists.length !== 1 || (protectedLists[0].heading === selected.heading &&
			protectedLists[0].ordinal === selected.ordinal)) return;
	}
	const current = await readers.items(selected);
	if (!valid(current) || current.hash !== summary.hash) return;
	const remove = request.kind === "remove-task" || request.kind === "remove-item";
	const anchor = request.kind === "set-checked" || remove ? request.item : request.after;
	const items = current.value.filter(item => item.text === anchor);
	if (items.length !== 1) return;
	if (request.kind === "add-item" && request.before !== undefined) {
		const following = current.value.filter(item => item.text === request.before);
		if (following.length !== 1 || current.value.some(item => item.text === request.text)) return;
		const nextSibling = current.value.slice(current.value.indexOf(items[0]) + 1)
			.find(item => item.depth <= items[0].depth);
		if (nextSibling !== following[0] || following[0].depth !== items[0].depth ||
			following[0].parent !== items[0].parent) return;
	}
	if (request.kind === "set-checked" &&
		(items[0].checked === null || (!allowUnchanged && items[0].checked === request.checked))) return;
	if (remove) {
		const index = current.value.indexOf(items[0]);
		if ((request.kind === "remove-task" && items[0].checked === null) || (index + 1 < current.value.length &&
			current.value[index + 1].depth > items[0].depth)) return;
	}
	return { operation: request.kind === "set-checked" ? "list-set-checked" : remove ? "list-remove-item" : "list-add-item",
		arguments: { list: { heading: selected.heading, ordinal: selected.ordinal },
			...(request.kind === "set-checked" ? { match: request.item, checked: request.checked } :
				remove ? { match: request.item } : { text: request.text, after: request.after }) },
		hash: current.hash, readers: ["lists", "items"], target: selected.heading,
		...(request.kind === "set-checked" && allowUnchanged ? { unchanged: items[0].checked === request.checked } : {}) };
}
