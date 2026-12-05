import { bindLiteralCell, type LiteralCell } from "./mellum-table.ts";

function literal(raw: string): string | undefined {
	const text = raw.trim();
	let value: unknown = text;
	if (text.startsWith('"')) { try { value = JSON.parse(text); } catch { return; } }
	else if (/["`\r\n.!?;:,|\\]|\b(?:if|unless|until|provided|assuming|then|and|or|also|before|after|when|wait|ask|except|only)\b/i.test(text)) return;
	if (typeof value !== "string" || !value || value !== value.trim() || value.length > 240 || /[\r\n|\\]/.test(value)) return;
	return value;
}

/** Own both literal assignments; never consume an extra clause or conditional. */
export function ownedCellPair(prompt: string): [LiteralCell, LiteralCell] | undefined {
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	if (text.length > 4096 || /[\r\n]/.test(text)) return;
	const token = '("(?:[^"\\\\\\r\\n]|\\\\.)*"|[^"\\r\\n]+?)';
	const found = new RegExp(`^change\\s+two\\s+cells\\s+for\\s+${token}\\s+in\\s+${token}:\\s*${token}\\s+must\\s+become\\s+${token}\\s+and\\s+${token}\\s+must\\s+become\\s+${token}\\s*[.!]?$`, "i").exec(text);
	if (!found) return;
	const [label, table, first, a, second, b] = found.slice(1).map(literal);
	if (!label || !table || !first || !a || !second || !b || first.toLowerCase() === second.toLowerCase()) return;
	return [{ table, label, column: first, value: a, preserveLabel: true },
		{ table, label, column: second, value: b, preserveLabel: true }];
}

export async function bindOwnedCellPair(request: [LiteralCell, LiteralCell], readers: Parameters<typeof bindLiteralCell>[1]) {
	const first = await bindLiteralCell(request[0], readers);
	const second = await bindLiteralCell(request[1], readers);
	if (!first || !second || first.hash !== second.hash ||
		JSON.stringify(first.arguments.table) !== JSON.stringify(second.arguments.table) ||
		JSON.stringify(first.arguments.where) !== JSON.stringify(second.arguments.where) ||
		first.arguments.column === second.arguments.column) return;
	return { hash: first.hash, unchanged: first.unchanged && second.unchanged, readers:["tables","rows"],
		operations: [first, second].map(binding => ({ operation: "table-update-cell", arguments: binding.arguments })) };
}
