import { withFileMutationQueue, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { createHash, randomBytes } from "node:crypto";
import { chmod, copyFile, readFile, rename, rm, stat } from "node:fs/promises";
import { basename, dirname, join, resolve } from "node:path";
import type { TSchema } from "typebox";

import type { ResolvedBinary } from "./binary.ts";
import { parseLevelOutline } from "./literal-binding.ts";
import { extractMarkdownPath, parseListSummary } from "./minicpm-list.ts";
import { processError, runIncise, type Exec } from "./runner.ts";
import { parseTableSummary } from "./safe-routed.ts";

/*
 * Experimental opt-in profile (INCISE_PROFILE=plan): one `markdown_plan` tool.
 *
 * The model chooses a short list of plain-verb steps. Before every provider
 * request the host reads the requested Markdown file with the Incise readers
 * and replaces the tool's parameters with a schema grounded to that document:
 * headings, lists, items, table rows and frontmatter keys become enums, so a
 * grammar-constrained backend cannot emit an address that does not exist.
 * Execution is all-or-nothing on a temporary copy, and the receipt reports the
 * actual result of every step.
 */

export const PLAN_TOOL_NAME = "markdown_plan";

export const PLAN_GUIDE = `You plan edits to a Markdown document. Reply with one JSON object.

decision: "edit" to change the document; "ask" if the request tells you to ask the user (for example the target is ambiguous or approval is needed), a stated precondition is not met, or a target the user named is not in this document; "answer" for a question that needs no edit. For ask/answer put the question or answer in message and leave steps empty. For edit, message is one short sentence and steps lists every change in order.

Operations (each name starts with the kind of thing it changes: list, table, section or field):
- list_check_item / list_uncheck_item: tick or untick an existing checkbox ("mark done", "complete" = check; "reopen", "clear the tick", "mark not done" = uncheck). Never removes or adds items.
- list_add_item_after: new item directly after an existing item, at that item's level ("between A and B" = after A). list_add_item_at: new item at the start or end of the list.
- list_remove_item: delete a list item.
- List markers, checkboxes and ordered-list numbering are maintained automatically: send only the item's words, and never renumber or rewrite a list yourself.
- table_add_row: values in column order. table_update_cell / table_delete_row: the row is chosen by its label.
- section_append_text: add text to the end of a section's own body. section_replace_text: the complete new own body of a section, in one step (its subsections are kept).
- section_add_subsection: new heading inside parent, as its first or last subsection ("final/last child of X" = parent X, at last). section_add_sibling: new heading at the same level, directly before or after next_to. body is the new section's complete text ("" if none was requested).
- section_delete: removes it and its subsections. section_rename. section_set_level: subsections move with it.
- field_set (existing frontmatter key) / field_add (new key) / field_delete: frontmatter. type is the type the user asked for: integer, number (decimal), boolean, string, or null. "true" as a string is type string.

Targets and item texts are restricted to the document's actual values; new text is plain text without Markdown markers. Always name targets as they appear in the document now, before any step; renames made by earlier steps in the same plan are applied automatically. Change only what was requested.`;

export interface Address { heading: string; ordinal: number }

export interface PlanGrounding {
	path: string;
	displayPath: string;
	hash: string;
	content: string;
	outline: Array<{ path: string; level: number }>;
	sections: string[];
	lists: Record<string, Address>;
	items: string[];
	tables: Record<string, Address>;
	columns: string[];
	rows: Record<string, Record<string, string>>;
	keys: string[];
	/** Items of each list, and rows/columns of each table, so a step can only address its own target's contents. */
	listItems: Record<string, string[]>;
	tableData: Record<string, { columns: string[]; rows: Record<string, Record<string, string>> }>;
}

export type PlanStep = Record<string, unknown> & { op: string };
export interface CoreOperation { operation: string; args: Record<string, unknown>; step: number; verb: string }

const MAX_INLINE_DOCUMENT = 24_000;

export function sha256(text: string | Buffer): string {
	return createHash("sha256").update(text).digest("hex");
}

function labels(entries: Address[]): Record<string, Address> {
	const count = new Map<string, number>();
	for (const entry of entries) count.set(entry.heading, (count.get(entry.heading) ?? 0) + 1);
	const out: Record<string, Address> = {};
	for (const entry of entries) {
		const label = count.get(entry.heading) === 1 ? entry.heading : `${entry.heading} [${entry.ordinal}]`;
		out[label] = { heading: entry.heading, ordinal: entry.ordinal };
	}
	return out;
}

/** Row label: the first column whose value is unique in that table; all cells otherwise. */
export function rowLabels(columns: string[], rows: string[][]): Record<string, Record<string, string>> {
	const out: Record<string, Record<string, string>> = {};
	for (const row of rows) {
		const index = columns.findIndex((_, i) => rows.filter(other => other[i] === row[i]).length === 1);
		if (index >= 0) out[`${columns[index]} = ${row[index]}`] = { [columns[index]]: row[index] };
		else out[columns.map((c, i) => `${c} = ${row[i]}`).join(", ")] = Object.fromEntries(columns.map((c, i) => [c, row[i]]));
	}
	return out;
}

async function reader(exec: Exec, binary: string, args: string[], signal?: AbortSignal) {
	const result = await runIncise(exec, binary, args, signal);
	if (result.code !== 0 || result.payload.ok === false) throw processError(result);
	return result.payload;
}

/** Read one document through the Incise readers; every reader must agree on the hash. */
export async function groundDocument(exec: Exec, binary: string, path: string, displayPath: string,
	signal?: AbortSignal): Promise<PlanGrounding> {
	const bytes = await readFile(path);
	const hash = sha256(bytes);
	const [outline, lists, tables, keys] = await Promise.all(
		["outline", "lists", "tables", "keys"].map(name => reader(exec, binary, [name, path], signal)));
	const listAddresses = labels(parseListSummary(String(lists.text ?? "")));
	const tableEntries = parseTableSummary(String(tables.text ?? ""));
	const tableAddresses = labels(tableEntries);
	const items: string[] = [];
	const listItems: PlanGrounding["listItems"] = {};
	for (const [label, address] of Object.entries(listAddresses)) {
		const got = await reader(exec, binary, ["items", path, "--args", JSON.stringify({ list: address })], signal);
		listItems[label] = ((got.list as { items?: Array<{ text: string }> } | undefined)?.items ?? []).map(item => item.text);
		items.push(...listItems[label]);
	}
	const columns: string[] = [];
	let rows: Record<string, Record<string, string>> = {};
	const tableData: PlanGrounding["tableData"] = {};
	for (const [label, address] of Object.entries(tableAddresses)) {
		const got = await reader(exec, binary, ["rows", path, "--args", JSON.stringify({ table: address })], signal);
		const table = got.rows as { columns: string[]; rows: string[][] } | undefined;
		if (!table) continue;
		columns.push(...table.columns);
		const labelled = rowLabels(table.columns, table.rows);
		rows = { ...rows, ...labelled };
		tableData[label] = { columns: table.columns, rows: labelled };
	}
	const frontmatter = keys.frontmatter as { state?: string; keys?: Array<{ path: string }> } | undefined;
	const hashes = [outline, lists, tables, keys].map(p => p.hash).filter(h => typeof h === "string");
	if (hashes.some(h => h !== hash)) throw new Error("The file changed while Incise was reading it. Nothing was planned; try again.");
	const levelled = (parseLevelOutline(String(outline.text ?? "")) ?? []).map(({ path, level }) => ({ path, level }));
	const unique = (xs: string[]) => [...new Set(xs)].sort();
	return {
		path, displayPath, hash, content: bytes.toString("utf8"),
		outline: levelled,
		sections: unique(levelled.map(entry => entry.path)),
		lists: listAddresses, items: unique(items), tables: tableAddresses,
		columns: unique(columns), rows,
		keys: unique((frontmatter?.keys ?? []).map(key => key.path)),
		listItems, tableData,
	};
}

// ------------------------------------------------------------------ schemas

const STRING = { type: "string" };
const enumOf = (values: string[]) => ({ enum: values.length ? values : [""] });

function step(op: string, required: string[], properties: Record<string, unknown>) {
	return { type: "object", properties: { op: { const: op }, ...properties }, required: ["op", ...required], additionalProperties: false };
}

/** The main model only routes: it names the file; the host plans with the user's own words. */
export const TOOL_PARAMETERS = {
	type: "object",
	properties: { path: { type: "string", description: "The Markdown file the user's request is about." } },
	required: ["path"],
	additionalProperties: false,
};

export function groundedParameters(g: PlanGrounding): Record<string, unknown> {
	const section = enumOf(g.sections), list = enumOf(Object.keys(g.lists)), key = enumOf(g.keys);
	const steps: unknown[] = [];
	for (const [label, own] of Object.entries(g.listItems)) {
		const list = { const: label }, item = enumOf(own);
		steps.push(
			step("list_check_item", ["list", "item"], { list, item }),
			step("list_uncheck_item", ["list", "item"], { list, item }),
			step("list_add_item_after", ["list", "after_item", "text"], { list, after_item: item, text: STRING }),
			step("list_remove_item", ["list", "item"], { list, item }));
	}
	steps.push(step("list_add_item_at", ["list", "at", "text"], { list, at: { enum: ["start", "end"] }, text: STRING }));
	for (const [label, data] of Object.entries(g.tableData)) {
		const table = { const: label }, row = enumOf(Object.keys(data.rows)), width = data.columns.length;
		steps.push(
			step("table_add_row", ["table", "values"], { table, values: { type: "array", items: STRING, minItems: width, maxItems: width },
				position: { enum: ["start", "end"] } }),
			step("table_update_cell", ["table", "row", "column", "value"], { table, row, column: enumOf(data.columns), value: STRING }),
			step("table_delete_row", ["table", "row"], { table, row }));
	}
	steps.push(
		step("section_append_text", ["section", "text"], { section, text: STRING }),
		step("section_replace_text", ["section", "text"], { section, text: { type: "string", minLength: 1 } }),
		step("section_add_subsection", ["parent", "at", "heading", "body"], { parent: section, at: { enum: ["first", "last"] }, heading: STRING, body: STRING }),
		step("section_add_sibling", ["next_to", "side", "heading", "body"], { next_to: section, side: { enum: ["before", "after"] }, heading: STRING, body: STRING }),
		step("section_delete", ["section"], { section }),
		step("section_rename", ["section", "new_heading"], { section, new_heading: STRING }),
		step("section_set_level", ["section", "level"], { section, level: { type: "integer", minimum: 1, maximum: 6 } }),
	);
	const typed: Array<[string, unknown]> = [["string", STRING], ["integer", { type: "integer" }], ["number", { type: "number" }],
		["boolean", { type: "boolean" }], ["null", { type: "null" }]];
	for (const [op, name, schema] of [["field_set", "key", key], ["field_add", "new_key", STRING]] as const) {
		for (const [type, value] of typed) steps.push(step(op, [name, "type", "value"], { [name]: schema, type: { const: type }, value }));
	}
	steps.push(step("field_delete", ["key"], { key }));
	return {
		type: "object",
		properties: {
			decision: { enum: ["edit", "ask", "answer"] },
			message: STRING,
			steps: { type: "array", items: { anyOf: steps } },
		},
		required: ["decision", "message", "steps"],
		additionalProperties: false,
	};
}

/** Planner messages: the structure measured in the single-response experiment. */
export function plannerMessages(g: PlanGrounding, request: string): Array<{ role: string; content: string }> {
	const name = basename(g.displayPath);
	const view = g.content.length <= MAX_INLINE_DOCUMENT ? `\`\`\`markdown\n${g.content}\`\`\`` :
		`(document is ${g.content.length} characters; only its structure is listed)`;
	return [
		{ role: "system", content: PLAN_GUIDE },
		{ role: "user", content: `Document \`${name}\`:\n${view}\n\nHeading paths (level, then full path):\n` +
			g.outline.map(entry => `level ${entry.level}: ${entry.path}`).join("\n") + `\n\nRequest: ${request}` },
	];
}

/** The user's request without a leading "In `file.md`:" locator. */
export function requestText(prompt: string): string {
	return prompt.trim().replace(/^in\s+`[^`]+`\s*:\s*/i, "").trim();
}

export interface PlannerModel { baseUrl: string; id: string; api?: string; headers?: Record<string, string>; samplingParams?: Record<string, unknown> }
export type Planner = (model: PlannerModel, messages: Array<{ role: string; content: string }>, schema: unknown, signal?: AbortSignal) => Promise<unknown>;

/** One grammar-constrained chat completion; response_format enforces the full grounded schema. */
export const httpPlanner: Planner = async (model, messages, schema, signal) => {
	if (model.api && model.api !== "openai-completions") throw new PlanRefusal("The plan profile needs an OpenAI-compatible chat completions model.");
	const sampling = { ...(model.samplingParams ?? {}) };
	delete sampling.parallel_tool_calls;
	const response = await fetch(`${model.baseUrl.replace(/\/$/, "")}/chat/completions`, {
		method: "POST", signal,
		headers: { "content-type": "application/json", ...(model.headers ?? {}),
			...(process.env.INCISE_PLAN_API_KEY ? { authorization: `Bearer ${process.env.INCISE_PLAN_API_KEY}` } : {}) },
		body: JSON.stringify({ model: model.id, messages, max_tokens: 1500, stream: false, ...sampling,
			response_format: { type: "json_schema", json_schema: { name: "plan", schema } } }),
	});
	if (!response.ok) throw new Error(`The planner request failed with HTTP ${response.status}. Nothing was applied.`);
	const body = await response.json() as { choices?: Array<{ message?: { content?: string } }> };
	const content = body.choices?.[0]?.message?.content ?? "";
	try { return JSON.parse(content); } catch { throw new PlanRefusal("The planner did not return a valid plan. Nothing was applied."); }
};

// ------------------------------------------------------------------ validation + translation

const TEXT_FIELDS = ["text", "heading", "new_heading", "body"];

function choose<T>(table: Record<string, T>, label: unknown, field: string): T {
	if (typeof label === "string" && label in table) return table[label];
	throw new PlanRefusal(`\`${field}\` must be one of: ${Object.keys(table).map(v => JSON.stringify(v)).join(", ") || "(none in this document)"}.`);
}

function member(values: string[], value: unknown, field: string): string {
	if (typeof value === "string" && values.includes(value)) return value;
	throw new PlanRefusal(`\`${field}\` ${JSON.stringify(value)} is not in this document. Valid: ${values.slice(0, 40).map(v => JSON.stringify(v)).join(", ") || "(none)"}.`);
}

function plain(value: unknown, field: string, allowEmpty = true): string {
	if (typeof value !== "string" || (!allowEmpty && !value.trim())) throw new PlanRefusal(`\`${field}\` must be ${allowEmpty ? "a string" : "non-empty text"}.`);
	return value.trim();
}

/** A new heading is one heading's text: leading # marks are dropped, a path is refused. */
function newHeading(value: unknown, field: string): string {
	const heading = plain(value, field, false).replace(/^#+\s*/, "");
	if (heading.includes(" > ")) throw new PlanRefusal(`\`${field}\` must be the new heading's own text, not a path like ${JSON.stringify(heading)}.`);
	return heading;
}

/** Section text never carries headings; new headings are separate steps. */
function sectionText(value: unknown, field: string, allowEmpty: boolean): string {
	const text = plain(value, field, allowEmpty);
	if (/^#{1,6}\s/m.test(text)) throw new PlanRefusal(`\`${field}\` contains a heading line. Section text is only the body; add new headings with add_subsection or add_sibling, and never repeat existing headings.`);
	return text;
}

/** A leading list marker or checkbox copied into new item text is not content. */
export function itemWords(text: string): string {
	return text.replace(/^\s*(?:[-*+]|\d+[.)])?\s*(?:\[[ xX]\]\s*)?/, "").trim() || text.trim();
}

function typedValue(type: unknown, value: unknown): unknown {
	switch (type) {
		case "null": return null;
		case "boolean": if (typeof value === "boolean") return value; break;
		case "integer": if (typeof value === "number" && Number.isInteger(value)) return value; break;
		case "number": if (typeof value === "number" && Number.isFinite(value)) return value; break;
		case "string": if (typeof value === "string") return value.match(/^"(.*)"$/s)?.[1] ?? value.match(/^'(.*)'$/s)?.[1] ?? value; break;
	}
	throw new PlanRefusal(`A frontmatter value of type ${JSON.stringify(type)} cannot be ${JSON.stringify(value)}.`);
}

export class PlanRefusal extends Error {}

/** Validate a plan against the grounding and translate it to Incise core operations. */
export function translatePlan(steps: unknown, g: PlanGrounding): CoreOperation[] {
	if (!Array.isArray(steps) || steps.length === 0) throw new PlanRefusal("An edit plan needs at least one step.");
	if (steps.length > 24) throw new PlanRefusal("A plan may contain at most 24 steps.");
	const renames: Array<[string, string]> = [];
	const carry = (path: string) => {
		for (const [from, to] of renames) if (path === from || path.startsWith(from + " > ")) path = to + path.slice(from.length);
		return path;
	};
	const sectionOf = (value: unknown, field: string) => carry(member(g.sections, value, field));
	const ownItems = (s: PlanStep) => g.listItems[String(s.list)] ?? g.items;
	const ownTable = (s: PlanStep) => g.tableData[String(s.table)];
	const ownRow = (s: PlanStep) => choose(ownTable(s)?.rows ?? g.rows, s.row, "row");
	const ownColumn = (s: PlanStep) => member(ownTable(s)?.columns ?? g.columns, s.column, "column");
	const addressOf = (table: Record<string, Address>, value: unknown, field: string): Address => {
		const address = choose(table, value, field);
		return { heading: carry(address.heading), ordinal: address.ordinal };
	};
	return steps.map((raw, index): CoreOperation => {
		if (!raw || typeof raw !== "object" || typeof (raw as PlanStep).op !== "string") throw new PlanRefusal(`Step ${index + 1} has no op.`);
		const s = raw as PlanStep;
		for (const field of TEXT_FIELDS) if (typeof s[field] === "string") s[field] = (s[field] as string).trim();
		const at = (operation: string, args: Record<string, unknown>): CoreOperation => ({ operation, args, step: index + 1, verb: s.op });
		switch (s.op) {
			case "list_check_item": case "list_uncheck_item":
				return at("list-set-checked", { list: addressOf(g.lists, s.list, "list"), match: member(ownItems(s), s.item, "item"), checked: s.op === "list_check_item" });
			case "list_add_item_after":
				return at("list-add-item", { list: addressOf(g.lists, s.list, "list"), after: member(ownItems(s), s.after_item, "after_item"), text: itemWords(plain(s.text, "text", false)) });
			case "list_add_item_at":
				if (s.at !== "start" && s.at !== "end") throw new PlanRefusal("`at` must be \"start\" or \"end\".");
				return at("list-add-item", { list: addressOf(g.lists, s.list, "list"), position: s.at, text: itemWords(plain(s.text, "text", false)) });
			case "list_remove_item":
				return at("list-remove-item", { list: addressOf(g.lists, s.list, "list"), match: member(ownItems(s), s.item, "item") });
			case "table_add_row":
				if (!Array.isArray(s.values) || !s.values.every(v => typeof v === "string")) throw new PlanRefusal("`values` must be an array of strings in column order.");
				return at("table-add-row", { table: addressOf(g.tables, s.table, "table"), values: s.values, position: s.position === "start" ? "start" : "end" });
			case "table_update_cell":
				return at("table-update-cell", { table: addressOf(g.tables, s.table, "table"), where: ownRow(s),
					column: ownColumn(s), value: plain(s.value, "value") });
			case "table_delete_row":
				return at("table-delete-row", { table: addressOf(g.tables, s.table, "table"), where: ownRow(s) });
			case "section_append_text":
				return at("section-append", { section: sectionOf(s.section, "section"), text: sectionText(s.text, "text", false) });
			case "section_replace_text":
				return at("section-replace-body", { section: sectionOf(s.section, "section"), body: sectionText(s.text, "text", false), overwrite: true });
			case "section_add_subsection": case "section_add_sibling": {
				const child = s.op === "section_add_subsection";
				const position = child ? (s.at === "first" ? "first-child" : s.at === "last" ? "last-child" : undefined)
					: (s.side === "before" || s.side === "after" ? s.side : undefined);
				if (!position) throw new PlanRefusal(child ? "`at` must be \"first\" or \"last\"." : "`side` must be \"before\" or \"after\".");
				const heading = newHeading(s.heading, "heading");
				const body = sectionText(s.body ?? "", "body", true);
				return at("section-insert", { section: sectionOf(child ? s.parent : s.next_to, child ? "parent" : "next_to"), position, heading, ...(body ? { body } : {}) });
			}
			case "section_delete":
				return at("section-delete", { section: sectionOf(s.section, "section"), subtree: true });
			case "section_rename": {
				const section = sectionOf(s.section, "section");
				const heading = newHeading(s.new_heading, "new_heading");
				const parent = section.includes(" > ") ? section.slice(0, section.lastIndexOf(" > ")) : "";
				renames.push([section, parent ? `${parent} > ${heading}` : heading]);
				return at("section-rename", { section, heading });
			}
			case "section_set_level":
				if (!Number.isInteger(s.level) || (s.level as number) < 1 || (s.level as number) > 6) throw new PlanRefusal("`level` must be an integer from 1 to 6.");
				return at("section-set-level", { section: sectionOf(s.section, "section"), level: s.level, subtree: true });
			case "field_set":
				return at("frontmatter-set-typed", { key: member(g.keys, s.key, "key"), value: typedValue(s.type, s.value) });
			case "field_add":
				return at("frontmatter-set-typed", { key: plain(s.new_key, "new_key", false), value: typedValue(s.type, s.value) });
			case "field_delete":
				return at("frontmatter-delete", { key: member(g.keys, s.key, "key") });
			default:
				throw new PlanRefusal(`Step ${index + 1} has unknown op ${JSON.stringify(s.op)}.`);
		}
	});
}

// ------------------------------------------------------------------ execution

export interface PlanResult { descriptions: string[]; hash: string; changed: boolean }
export interface StagedPlan { temp: string; descriptions: string[]; before: Buffer; after: Buffer }

/** Apply every operation to a temporary copy beside the file. The original is not touched. */
export async function stagePlan(exec: Exec, binary: string, path: string, expectedHash: string,
	operations: CoreOperation[], signal?: AbortSignal): Promise<StagedPlan> {
	const temp = join(dirname(path), `.${basename(path)}.incise-plan-${randomBytes(6).toString("hex")}`);
	await copyFile(path, temp);
	try {
		const before = await readFile(temp);
		if (sha256(before) !== expectedHash) throw new PlanRefusal("The file changed after it was read. Nothing was applied; plan again from the current document.");
		const descriptions: string[] = [];
		for (const op of operations) {
			const result = await runIncise(exec, binary, [op.operation, temp, "--args", JSON.stringify(op.args)], signal);
			if (result.code !== 0 || result.payload.ok === false) {
				const why = String(result.payload.error ?? `incise exited ${result.code}`).split("\n")[0];
				throw new PlanRefusal(`Nothing was applied. Step ${op.step} (${op.verb}) was refused: ${why}`);
			}
			descriptions.push(String(result.payload.description ?? "").replaceAll(temp, path).replaceAll(basename(temp), basename(path)));
		}
		return { temp, descriptions, before, after: await readFile(temp) };
	} catch (error) {
		await rm(temp, { force: true });
		throw error;
	}
}

export async function discardStaged(staged: StagedPlan): Promise<void> {
	await rm(staged.temp, { force: true });
}

/** Replace the original with the staged copy, only if the original still has the bytes the plan was made from. */
export async function commitStaged(path: string, staged: StagedPlan): Promise<PlanResult> {
	try {
		if (!(await readFile(path)).equals(staged.before)) throw new PlanRefusal("The file changed while the plan was being applied. Nothing was applied; plan again from the current document.");
		const changed = !staged.after.equals(staged.before);
		if (changed) {
			await chmod(staged.temp, (await stat(path)).mode);
			await rename(staged.temp, path);
		}
		return { descriptions: staged.descriptions, hash: sha256(staged.after), changed };
	} finally {
		await rm(staged.temp, { force: true });
	}
}

/** Stage and commit in one step (no review). */
export async function applyAtomically(exec: Exec, binary: string, path: string, expectedHash: string,
	operations: CoreOperation[], signal?: AbortSignal): Promise<PlanResult> {
	return commitStaged(path, await stagePlan(exec, binary, path, expectedHash, operations, signal));
}

/** Numbered changed regions between two texts (line LCS; documents here are small). */
export function changedRegions(before: string, after: string): string[] {
	const a = before.split("\n"), b = after.split("\n");
	if (a.length * b.length > 4_000_000) return [`(document too large to compare line by line: ${a.length} lines before, ${b.length} after)`];
	const m = a.length, n = b.length;
	const lcs = Array.from({ length: m + 1 }, () => new Int32Array(n + 1));
	for (let i = m - 1; i >= 0; i--) for (let j = n - 1; j >= 0; j--)
		lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
	const regions: string[] = [];
	let current: string[] = [];
	const flush = () => { if (current.length) { regions.push(current.join("\n")); current = []; } };
	let i = 0, j = 0;
	while (i < m || j < n) {
		if (i < m && j < n && a[i] === b[j]) { flush(); i++; j++; }
		else if (i < m && (j === n || lcs[i + 1][j] >= lcs[i][j + 1])) { current.push(`- ${a[i]}`); i++; }
		else { current.push(`+ ${b[j]}`); j++; }
	}
	flush();
	return regions;
}

export const REVIEW_GUIDE = `You check an edit to a Markdown file before it is saved. You see the user's request and every changed region, numbered. Lines starting with "- " were removed and lines starting with "+ " were added.

A change is requested if the request asks for it directly or it is a necessary part of a requested change (for example, a heading's subsections moving with it, or the numbers of a numbered list updating). A change is unrequested if the request did not ask for it.

Report the numbers of every unrequested change, whether everything the request asked for is present in the changes, and in one sentence what is wrong, if anything.`;

export function reviewMessages(request: string, display: string, regions: string[]): Array<{ role: string; content: string }> {
	return [
		{ role: "system", content: REVIEW_GUIDE },
		{ role: "user", content: `Request: ${request}\n\nChanges to \`${basename(display)}\`:\n` +
			regions.map((region, k) => `[${k + 1}]\n${region}`).join("\n\n") },
	];
}

export function reviewSchema(count: number): Record<string, unknown> {
	return {
		type: "object",
		properties: {
			unrequested_changes: { type: "array", items: { enum: Array.from({ length: count }, (_, k) => k + 1) } },
			everything_requested_done: { type: "boolean" },
			problem: STRING,
		},
		required: ["unrequested_changes", "everything_requested_done", "problem"],
		additionalProperties: false,
	};
}

/** A review objection, as feedback for one corrected plan; undefined when the review passes. */
export function reviewObjection(review: unknown, regions: string[]): string | undefined {
	const r = review as { unrequested_changes?: unknown; everything_requested_done?: unknown; problem?: unknown } | undefined;
	const extra = Array.isArray(r?.unrequested_changes) ? r!.unrequested_changes.filter(n => Number.isInteger(n) && (n as number) >= 1 && (n as number) <= regions.length) as number[] : [];
	const missing = r?.everything_requested_done === false;
	if (!extra.length && !missing) return undefined;
	const parts: string[] = [];
	if (extra.length) parts.push(`it made changes the request did not ask for:\n${extra.map(k => regions[k - 1]).join("\n\n")}`);
	if (missing) parts.push("it did not do everything the request asked for");
	const problem = typeof r?.problem === "string" && r.problem.trim() ? ` (${r.problem.trim()})` : "";
	return `A check of the resulting changes found that ${parts.join(", and ")}${problem}.`;
}

/** An ask always ends with an explicit question to the user. */
export function askText(message: unknown): string {
	const text = String(message ?? "").trim();
	return /\?\s*$/.test(text) || /\?/.test(text.split("\n").pop() ?? "") ? text : `${text}${text ? "\n\n" : ""}Should I go ahead?`;
}

// ------------------------------------------------------------------ Pi wiring

export interface PlanProfileOptions { terminate?: boolean; planner?: Planner; review?: boolean }

export function installPlanProfile(pi: ExtensionAPI, binary: ResolvedBinary, options: PlanProfileOptions = {}): void {
	const exec: Exec = pi.exec.bind(pi);
	const terminate = options.terminate ?? true;
	const planner = options.planner ?? httpPlanner;
	const review = options.review ?? false; // measured to hurt with Gemma 4; opt-in only
	let prompt = "";

	pi.on("before_agent_start", (event) => {
		prompt = "prompt" in event ? String(event.prompt ?? "") : "";
		return { systemPrompt: `${event.systemPrompt}\n\nFor any request that reads or changes a Markdown file, call ${PLAN_TOOL_NAME} once with that file's path. ` +
			`It reads the file, carries out the user's request exactly as they wrote it, and reports the actual result. Do not edit Markdown with other tools.` };
	});

	pi.registerTool({
		name: PLAN_TOOL_NAME,
		label: PLAN_TOOL_NAME,
		description: "Carry out the user's request on one Markdown file: Incise reads the file, plans every requested change with " +
			"addresses restricted to the document's actual headings, lists, rows and keys, applies the whole plan or nothing, and reports the actual result. " +
			"It also asks the user when the request is ambiguous or needs approval, and answers questions about the file.",
		promptSnippet: "Read or change a Markdown file with one grounded Incise plan",
		parameters: TOOL_PARAMETERS as unknown as TSchema,
		async execute(_id, params, signal, _onUpdate, ctx) {
			const display = String((params as { path?: string }).path ?? "").replace(/^@/, "");
			const path = resolve(ctx.cwd, display);
			const model = ctx.model as PlannerModel | undefined;
			if (!model?.baseUrl) throw new Error("The plan profile needs the active model's endpoint. Nothing was applied.");
			const request = requestText(prompt);
			if (!request) throw new Error("There is no user request to plan. Nothing was applied.");
			return withFileMutationQueue(path, async () => {
				const g = await groundDocument(exec, binary.path, path, display, signal);
				const messages = plannerMessages(g, request);
				const attempts: Array<{ plan: unknown; outcome: string }> = [];
				for (let attempt = 0; attempt < 2; attempt++) {
					let plan: { decision?: unknown; message?: unknown; steps?: unknown };
					let operations: CoreOperation[];
					let staged: StagedPlan | undefined;
					try {
						plan = await planner(model, messages, groundedParameters(g), signal) as typeof plan;
						if (plan?.decision === "ask" || plan?.decision === "answer") {
							const text = plan.decision === "ask" ? askText(plan.message) : String(plan.message ?? "");
							return { content: [{ type: "text", text }],
								details: { changed: false, decision: plan.decision, path, plan, attempts }, terminate };
						}
						if (plan?.decision !== "edit") throw new PlanRefusal("The planner returned no decision.");
						operations = translatePlan(structuredClone(plan.steps), g);
						staged = await stagePlan(exec, binary.path, path, g.hash, operations, signal);
						if (review) {
							const regions = changedRegions(staged.before.toString("utf8"), staged.after.toString("utf8"));
							const verdict = regions.length ? await planner(model, reviewMessages(request, display, regions), reviewSchema(regions.length), signal) : undefined;
							const objection = regions.length ? reviewObjection(verdict, regions) : undefined;
							if (objection) throw new PlanRefusal(objection);
						}
					} catch (error) {
						if (staged) await discardStaged(staged);
						if (!(error instanceof PlanRefusal)) throw error;
						const reason = error.message.replace(/^Nothing was applied\.\s*/, "");
						attempts.push({ plan: plan!, outcome: reason });
						messages.push({ role: "assistant", content: JSON.stringify(plan! ?? {}) },
							{ role: "user", content: `That plan was not saved. ${reason} Make a corrected plan for the same request. Change only what the request asks for.` });
						continue;
					}
					const result = await commitStaged(path, staged);
					const check = await runIncise(exec, binary.path, ["check", path], signal);
					const status = String((check.payload as Record<string, unknown>).status ?? "unknown");
					const found = (check.payload as { findings?: unknown[] }).findings;
					const findings = Array.isArray(found) ? found.length : 0;
					const lines = result.descriptions.map((d, i) => `${i + 1}. ${d}`);
					const text = result.changed
						? `Applied all ${operations.length} step${operations.length === 1 ? "" : "s"} to \`${display}\`:\n${lines.join("\n")}\nIncise check: ${status}${findings ? ` (${findings} finding${findings === 1 ? "" : "s"})` : ""}.`
						: `The plan applied cleanly but left \`${display}\` unchanged:\n${lines.join("\n")}`;
					return { content: [{ type: "text", text }],
						details: { changed: result.changed, hash: result.hash, path, plan, steps: operations, attempts, check: { status, findings } }, terminate };
				}
				throw new Error(`Nothing was applied. ${attempts.at(-1)?.outcome ?? "No plan could be made."}`);
			});
		},
	});
}
