/** A complete literal cell request, resolved to stored source by real readers.
 * Caller-authored filter/where arguments and replacement values are never escaped.
 */
import type { TableEntry } from "./safe-routed.ts";
import type { Snapshot } from "./literal-binding.ts";

export interface LiteralCell { table: string | null; column: string; label: string; value: string; identity?: string; preserveLabel?: boolean; entryIdentity?: boolean }

/** A complete, unquoted comma-separated row, in the inspected column order. */
export function literalRowAdd(prompt: string): { heading: string; values: string[] } | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^add\s+(?:this|an?)\s+(?:[A-Za-z][A-Za-z-]*\s+)?(?:entry|row)\s+at\s+the\s+end\s+of\s+(.+?):\s*(.+?)\s*\.?$/i.exec(text);
	if (!match) return;
	const heading = title(match[1]);
	const values = match[2].split(",").map(value => value.trim());
	const unsafe = /["“”`\r\n.!?;:]|\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except)\b/i;
	if (!heading || unsafe.test(heading) || values.length < 2 || values.length > 32 ||
		values.some(value => !value || value.length > 240 || unsafe.test(value) || barePipe(value))) return;
	return { heading, values };
}

function title(value: string): string | undefined {
	const text = value.trim().replace(/^"([^"\r\n]+)"$/, "$1");
	return text && text.length <= 240 && !/["\r\n.!?;]/.test(text) ? text : undefined;
}

function barePipe(text: string): boolean {
	for (let i = 0; i < text.length; i++) {
		if (text[i] === "\\") i++;
		else if (text[i] === "|") return true;
	}
	return false;
}

export function literalCell(prompt: string): LiteralCell | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^in\s+(?:the\s+)?(.+?)\s+table,\s*(?:change|set|update)\s+(?:the\s+)?(.+?)\s+for\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?(?:\s+(?:keep|preserve)\s+(.+?)\s*[.!]?)?$/i.exec(text);
	if (!match) return;
	const table = title(match[1]), column = title(match[2]), preserve = match[5];
	if (!table || !column) return;
	if (preserve && (preserve.length > 500 || /[.!?;\r\n]/.test(preserve) ||
		/\b(?:then|also|plus|or|ask|wait|read|inspect|verify|check|confirm|report|explain|summari[sz]e|change|set|update|rename|remove|delete|add|insert|mark|append)\b/i.test(preserve))) return;
	if (preserve?.replace(/\b(?:its|the|unchanged)\b/gi, "").split(/\s+and\s+|,/i).some(part =>
		part.trim().replace(/^"|"$/g, "").toLowerCase() === column.toLowerCase())) return;
	let label: unknown, value: unknown;
	try { label = JSON.parse(match[3]); value = JSON.parse(match[4]); } catch { return; }
	if (typeof label !== "string" || !label || /[\r\n]/.test(label) || typeof value !== "string" ||
		/[\r\n]/.test(value) || barePipe(value)) return;
	return { table, column, label, value };
}

/** Own a complete assignment; resolve its naming column through actual readers. */
export function literalAssignment(prompt: string): LiteralCell | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^assign\s+(.+?)\s+as\s+(?:the\s+)?(.+?)\s+for\s+(?:the\s+)?([A-Za-z][A-Za-z-]*)\s+named\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?(\s+keep\s+the\s+literal\s+pipe(?:\s+character)?\s+in\s+(?:the\s+)?\3\s+name\s*[.!]?)?$/i.exec(text);
	if (!match) return literalNamedCell(text) ?? literalEntryCell(text);
	for (const raw of [match[1], match[2]]) if (!raw.startsWith('"') &&
		/\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|as|for|named|keep|preserve)\b/i.test(raw)) return;
	const column = title(match[2]);
	let label: unknown, value: unknown;
	try { label = JSON.parse(match[4]); value = match[1].startsWith('"') ? JSON.parse(match[1]) : title(match[1]); } catch { return; }
	if (!column || typeof label !== "string" || !label || /[\r\n]/.test(label) ||
		typeof value !== "string" || /[\r\n]/.test(value) || barePipe(value)) return;
	return { table: null, column, label, value, identity: match[3], preserveLabel: match[5] !== undefined };
}

/** The same named-row assignment with its identity stated before the update. */
function literalNamedCell(text: string): LiteralCell | undefined {
	if (text.length > 16384) return;
	const match = /^for\s+(?:the\s+)?([A-Za-z][A-Za-z-]*)\s+named\s+("(?:[^"\\\r\n]|\\.)*"),\s*(?:set|change|update)\s+(?:the\s+)?(.+?)\s+to\s+(.+?)\s*[.!]?(\s+(?:keep|preserve)\s+(?:the\s+)?\1\s+name\s+and\s+the\s+rest\s+of\s+the\s+row\s*[.!]?)?$/i.exec(text);
	if (!match) return;
	for (const raw of [match[3], match[4]]) if (!raw.startsWith('"') &&
		/\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except|to|keep|preserve)\b/i.test(raw)) return;
	const column = title(match[3]);
	let label: unknown, value: unknown;
	try { label = JSON.parse(match[2]); value = match[4].startsWith('"') ? JSON.parse(match[4]) : title(match[4]); } catch { return; }
	if (!column || typeof label !== "string" || !label || /[\r\n]/.test(label) ||
		typeof value !== "string" || /[\r\n]/.test(value) || barePipe(value)) return;
	return { table: null, column, label, value, identity: match[1], preserveLabel: match[5] !== undefined };
}

/** A labelled entry whose kind must also occur in the actual table heading. */
function literalEntryCell(text: string): LiteralCell | undefined {
	if (text.length > 16384) return;
	const match = /^(?:change|set|update)\s+(?:the\s+)?(.+?)\s+of\s+(?:the\s+)?("(?:[^"\\\r\n]|\\.)*")\s+([A-Za-z][A-Za-z-]*)\s+entry\s+to\s+(.+?)\s+without\s+(?:altering|changing)\s+(?:its|the)\s+(?:label|name)\s+or\s+(?:any\s+)?other\s+cells\s*[.!]?$/i.exec(text);
	if (!match) return;
	for (const raw of [match[1], match[4]]) if (!raw.startsWith('"') &&
		/\b(?:if|unless|then|and|or|not|also|before|after|when|wait|ask|only|except|to|of|without|keep|preserve)\b/i.test(raw)) return;
	const column = title(match[1]);
	let label: unknown, value: unknown;
	try { label = JSON.parse(match[2]); value = match[4].startsWith('"') ? JSON.parse(match[4]) : title(match[4]); } catch { return; }
	if (!column || typeof label !== "string" || !label || /[\r\n]/.test(label) ||
		typeof value !== "string" || /[\r\n]/.test(value) || barePipe(value)) return;
	return { table: null, column, label, value, identity: match[3], preserveLabel: true, entryIdentity: true };
}

export function literalRowCell(prompt: string): LiteralCell | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^for\s+(?:the\s+)?(.+?)\s+row\s+in\s+(?:the\s+)?(.+?)(?:\s+table)?,\s*replace\s+(?:its|the)\s+(.+?)\s+cell\s+with\s+("(?:[^"\\\r\n]|\\.)*")\s+and\s+(?:retain|keep|preserve)\s+the\s+rest\s*[.!]?$/i.exec(text);
	if (!match) return;
	for (const raw of [match[1], match[2], match[3]]) if (!raw.startsWith('"') &&
		/\b(?:if|unless|then|and|also|before|after|when|wait|ask)\b/i.test(raw)) return;
	const table = title(match[2]), column = title(match[3]);
	let label: unknown, value: unknown;
	try { label = match[1].startsWith('"') ? JSON.parse(match[1]) : title(match[1]); value = JSON.parse(match[4]); } catch { return; }
	if (!table || !column || typeof label !== "string" || !label || /[\r\n]/.test(label) ||
		typeof value !== "string" || /[\r\n]/.test(value) || barePipe(value)) return;
	return { table, column, label, value };
}

function valid<T>(packet: Snapshot<T> | undefined): packet is Snapshot<T> {
	return packet !== undefined && /^[a-f0-9]{64}$/.test(packet.hash);
}

export async function bindLiteralCell(request: LiteralCell, readers: {
	tables(): Promise<Snapshot<TableEntry[]> | undefined>;
	rows(table: TableEntry): Promise<Snapshot<Record<string, unknown>> | undefined>;
}): Promise<{ hash: string; arguments: Record<string, unknown>; unchanged: boolean } | undefined> {
	if (request.table === null && !request.identity) return;
	const summary = await readers.tables();
	if (!valid(summary)) return;
	const parts = request.table?.split(">").map(part => part.trim().toLowerCase());
	const tables = parts ? summary.value.filter(table => {
		const actual = table.heading.split(">").map(part => part.trim().toLowerCase());
		return parts.every(Boolean) && actual.length >= parts.length && parts.every((part, index) =>
			part === actual[actual.length - parts.length + index]);
	}) : summary.value;
	if (parts && tables.length !== 1) return;
	const matchesLabel = (cell: string) => cell === request.label || (!request.label.includes("\\") && request.label.includes("|") &&
		cell.replace(/\\\|/g, "|") === request.label);
	const matches: { table: TableEntry; packet: Snapshot<Record<string, unknown>>; columns: string[]; output: number; row: string[]; key: number }[] = [];
	for (const table of tables) {
		if (request.entryIdentity && !table.heading.split(">").at(-1)!.toLowerCase().split(/[^a-z-]+/).some(word =>
			word === request.identity!.toLowerCase() || word === request.identity!.toLowerCase() + "s")) continue;
		if (!table.columns.some(column => column.toLowerCase() === request.column.toLowerCase())) continue;
		const packet = await readers.rows(table);
		if (!valid(packet) || packet.hash !== summary.hash || packet.value.hash !== packet.hash) return;
		const data = packet.value.rows as Record<string, unknown> | undefined;
		if (!data || data.heading !== table.heading || !Array.isArray(data.columns) || !Array.isArray(data.rows)) return;
		const columns = data.columns;
		if (!columns.every(col => typeof col === "string") || new Set(columns).size !== columns.length ||
			JSON.stringify(columns) !== JSON.stringify(table.columns) || data.total !== data.rows.length || data.matched !== data.rows.length ||
			!data.rows.every(row => Array.isArray(row) && row.length === columns.length && row.every(cell => typeof cell === "string"))) return;
		const exact = columns.indexOf(request.column);
		const possible = columns.flatMap((column, index) => column.toLowerCase() === request.column.toLowerCase() ? [index] : []);
		const output = exact >= 0 ? exact : possible.length === 1 ? possible[0] : -1;
		if (output < 0) return;
		let identity: number | undefined;
		if (request.identity) {
			const named = columns.flatMap((column, index) => column.toLowerCase() === request.identity!.toLowerCase() ||
				/^(?:name|title|label)$/i.test(column) || (request.entryIdentity &&
					(/^(?:asset|item)$/i.test(column) || column.toLowerCase() === request.identity!.toLowerCase() + " name")) ? [index] : []);
			if (named.length !== 1) {
				const possibleNames = named.length ? named : columns.map((_, index) => index);
				if ((data.rows as string[][]).some(row => possibleNames.some(index => matchesLabel(row[index])))) return;
				continue;
			}
			identity = named[0];
		}
		for (const row of data.rows as string[][]) for (let key = 0; key < row.length; key++) {
			if (identity !== undefined && key !== identity) continue;
			// A human's quoted display label may name a literal pipe. The private
			// binding copies the exact stored selector from the actual reader;
			// it never repairs or changes a caller's source-Markdown arguments.
			if (matchesLabel(row[key])) {
				if (request.preserveLabel && key === output && row[key] !== request.value) return;
				matches.push({ table, packet, columns, output, row, key });
			}
		}
	}
	if (matches.length !== 1) return;
	const selected = matches[0];
	return { hash: selected.packet.hash, arguments: { table: { heading: selected.table.heading, ordinal: selected.table.ordinal },
		where: { [selected.columns[selected.key]]: selected.row[selected.key] }, column: selected.columns[selected.output], value: request.value },
		unchanged: selected.row[selected.output] === request.value || selected.row[selected.output] === request.value.trim() };
}
