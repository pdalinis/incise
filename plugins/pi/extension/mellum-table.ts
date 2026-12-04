/** A complete literal cell request, resolved to stored source by real readers.
 * Caller-authored filter/where arguments and replacement values are never escaped.
 */
import type { TableEntry } from "./safe-routed.ts";
import type { Snapshot } from "./literal-binding.ts";

export interface LiteralCell { table: string; column: string; label: string; value: string }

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

function valid<T>(packet: Snapshot<T> | undefined): packet is Snapshot<T> {
	return packet !== undefined && /^[a-f0-9]{64}$/.test(packet.hash);
}

export async function bindLiteralCell(request: LiteralCell, readers: {
	tables(): Promise<Snapshot<TableEntry[]> | undefined>;
	rows(table: TableEntry): Promise<Snapshot<Record<string, unknown>> | undefined>;
}): Promise<{ hash: string; arguments: Record<string, unknown>; unchanged: boolean } | undefined> {
	const summary = await readers.tables();
	if (!valid(summary)) return;
	const parts = request.table.split(">").map(part => part.trim().toLowerCase());
	const tables = summary.value.filter(table => {
		const actual = table.heading.split(">").map(part => part.trim().toLowerCase());
		return parts.every(Boolean) && actual.length >= parts.length && parts.every((part, index) =>
			part === actual[actual.length - parts.length + index]);
	});
	if (tables.length !== 1) return;
	const table = tables[0], packet = await readers.rows(table);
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
	const matches: { row: string[]; key: number }[] = [];
	for (const row of data.rows as string[][]) for (let key = 0; key < row.length; key++) {
		// A human's quoted display label may name a literal pipe. The private
		// binding copies the exact stored selector from the actual reader;
		// it never repairs or changes a caller's source-Markdown arguments.
		if (row[key] === request.label || (!request.label.includes("\\") && request.label.includes("|") &&
			row[key].replace(/\\\|/g, "|") === request.label)) matches.push({ row, key });
	}
	if (matches.length !== 1) return;
	const selected = matches[0];
	return { hash: packet.hash, arguments: { table: { heading: table.heading, ordinal: table.ordinal },
		where: { [columns[selected.key]]: selected.row[selected.key] }, column: columns[output], value: request.value },
		unchanged: selected.row[output] === request.value || selected.row[output] === request.value.trim() };
}
