import { bindLiteralRequest, type LiteralReaders } from "./literal-binding.ts";

export interface MiniCpm5AppendCheckbox { section: string; text: string; list: string; item: string; preserveItem: string }

/** Own both ordered edits and the explicit unchanged-checkbox prerequisite. */
export function miniCpm5AppendCheckbox(prompt: string): MiniCpm5AppendCheckbox | undefined {
	const text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const match = /^append\s+("(?:[^"\\\r\n]|\\.)*")\s+to\s+(.+?)\.\s+then\s+mark\s+(.+?)\s+(?:as\s+)?(?:done|checked)\s+(?:under|in)\s+(.+?),\s+leaving\s+(.+?)\s+unchecked\.[ \t]*$/i.exec(text);
	if (!match) return;
	const label = (raw: string): string | undefined => {
		let value = raw.trim();
		if (value.startsWith('"')) { try { value = JSON.parse(value); } catch { return; } }
		else if (value.startsWith('“') && value.endsWith('”') || value.startsWith('`') && value.endsWith('`')) value = value.slice(1, -1);
		else if (/[.!?;,:]|\b(?:then|also|if|unless|and|or|before|after)\b/i.test(value)) return;
		return typeof value === "string" && value && value === value.trim() && value.length <= 240 && !/[\r\n]/.test(value) ? value : undefined;
	};
	let body: unknown;
	try { body = JSON.parse(match[1]); } catch { return; }
	if (typeof body !== "string" || !body || body !== body.trim() || body.length > 4000 || /[\r\n]/.test(body) || /^(?:#{1,6}(?:\s|$)|[-+*](?:\s|$)|\d+[.)](?:\s|$)|\||`{3}|~{3}|[-*_]{3,}$|={3,}$)/.test(body)) return;
	const section = label(match[2]), item = label(match[3]), list = label(match[4]), preserveItem = label(match[5]);
	return section && item && list && preserveItem ? { section, text: body, list, item, preserveItem } : undefined;
}

export async function bindMiniCpm5AppendCheckbox(request: MiniCpm5AppendCheckbox, readers: LiteralReaders) {
	if (request.item === request.preserveItem) return;
	const summary = await readers.lists();
	if (!summary || !/^[a-f0-9]{64}$/.test(summary.hash)) return;
	const parts = (value: string) => value.split(">").map(part => part.trim());
	const wanted = parts(request.list);
	const selected = summary.value.filter(entry => {
		const path = parts(entry.heading);
		return wanted.every(Boolean) && path.length >= wanted.length && wanted.every((part, index) => part === path[path.length-wanted.length+index]);
	});
	if (selected.length !== 1) return;
	const items = await readers.items(selected[0]);
	if (!items || items.hash !== summary.hash) return;
	const target = items.value.filter(item => item.text === request.item), preserved = items.value.filter(item => item.text === request.preserveItem);
	if (target.length !== 1 || preserved.length !== 1 || typeof target[0].checked !== "boolean" || preserved[0].checked !== false) return;
	const cached = { ...readers, async lists() { return summary; }, async items() { return items; } };
	const append = await bindLiteralRequest({ kind: "append", section: request.section, text: request.text }, cached, true);
	const checkbox = await bindLiteralRequest({ kind: "set-checked", list: request.list, item: request.item, checked: true }, cached, true);
	if (!append || !checkbox || append.hash !== items.hash || checkbox.hash !== items.hash) return;
	return { hash: items.hash, operations: [append, ...(checkbox.unchanged ? [] : [checkbox])].map(binding => ({ operation: binding.operation, arguments: binding.arguments })),
		readers: ["outline", "lists", "items"], unchanged: false,
		inspection: `The exact checkbox ${JSON.stringify(request.item)} was ${target[0].checked ? "checked" : "unchecked"}; the separate preserved item ${JSON.stringify(request.preserveItem)} was unchecked. Both were unique in the same inspected list.` };
}
