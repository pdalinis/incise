/** Evaluation candidate: explicit structural focus, not installed by index.ts. */
import { createHash } from "node:crypto";
import { lstat, readFile, realpath } from "node:fs/promises";
import { dirname, isAbsolute, relative, resolve, sep } from "node:path";
import { withFileMutationQueue } from "@earendil-works/pi-coding-agent";
import { stripPiPathPrefix, type ToolArguments } from "./normalize.ts";
import { parseListSummary } from "./minicpm-list.ts";
import { parseOutline, parseTableSummary } from "./safe-routed.ts";
import { processError, runIncise, type Exec, type IncisePayload } from "./runner.ts";

type Kind = "list" | "table" | "section" | "frontmatter";
type Property = { type: "string" | "boolean" | "integer"; enum?: unknown[]; minimum?: number; maximum?: number; description?: string };
type Properties = Record<string, Property>;
export interface FocusTool {
	name: string;
	description: string;
	parameters: { type: "object"; properties: Properties; required: string[]; additionalProperties: false };
	execute(input: unknown, signal?: AbortSignal): Promise<IncisePayload>;
}
interface Selection {
	path: string;
	root: string;
	hash: string;
	kind: Kind;
	address?: { heading: string; ordinal: number };
	columns?: string[];
	instructions?: InstructionFile[];
}
interface InstructionFile { path: string; hash: string | null; text?: string }
class InstructionsChanged extends Error {}
const MAX_INSTRUCTION_BYTES = 32_768;
interface PendingSelection {
	selection: Selection;
	first: IncisePayload;
	generation: number;
	candidates: Array<{ id: string; heading: string; ordinal: number }>;
}
class TargetChoice extends Error {
	readonly entries: Array<{ heading: string; ordinal: number }>;
	constructor(entries: Array<{ heading: string; ordinal: number }>) { super("Choose one target."); this.entries = entries; }
}
const string: Property = { type: "string" };
const boolean: Property = { type: "boolean" };
const hash = (data: Buffer) => createHash("sha256").update(data).digest("hex");

function parameters(properties: Properties, required = Object.keys(properties)): FocusTool["parameters"] {
	// The pinned LFM3 native parser accepts required fields in any order,
	// followed by optional fields. Show the model that grouping in the schema.
	const order = [...required, ...Object.keys(properties).filter(key => !required.includes(key))];
	return { type: "object", properties: Object.fromEntries(order.map(key => [key, properties[key]])), required, additionalProperties: false };
}

function validate(schema: FocusTool["parameters"], value: unknown): ToolArguments {
	if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Supply a flat argument object.");
	const args = value as ToolArguments;
	if (Object.keys(args).some(key => !Object.hasOwn(schema.properties, key))) throw new Error("Unexpected argument; use only this tool's published fields.");
	for (const key of schema.required) if (!Object.hasOwn(args, key)) throw new Error(`Missing ${JSON.stringify(key)}; copy this tool's required fields.`);
	for (const [key, value] of Object.entries(args)) {
		const p = schema.properties[key];
		const validType = p.type === "integer" ? Number.isSafeInteger(value) : typeof value === p.type;
		if (!validType || (p.enum && !p.enum.includes(value)) ||
			(p.minimum !== undefined && (value as number) < p.minimum) ||
			(p.maximum !== undefined && (value as number) > p.maximum)) throw new Error(`Invalid ${JSON.stringify(key)}; copy a value allowed by this tool's schema.`);
	}
	return args;
}

/** Focused tools deliberately refuse paths outside the current project or through symlinks. */
async function projectPath(cwd: string, raw: string): Promise<{ path: string; root: string }> {
	const root = await realpath(cwd);
	const path = resolve(root, stripPiPathPrefix(raw));
	const rel = relative(root, path);
	if (!rel || isAbsolute(rel) || rel.split(sep).some(p => p === ".." || p.startsWith(".")) || !/\.md$/i.test(path)) {
		throw new Error("Focus requires a non-hidden Markdown file inside the current project. Discover its relative path first.");
	}
	let current = root;
	for (const part of rel.split(sep)) {
		current = resolve(current, part);
		const info = await lstat(current).catch(() => { throw new Error("Cannot inspect that path. Discover an existing readable Markdown file in the project before calling md_focus."); });
		if (info.isSymbolicLink()) throw new Error("Focus refuses symlink traversal; select a regular copied Markdown file.");
	}
	if (!(await lstat(path)).isFile() || await realpath(path) !== path) throw new Error("Focus requires a regular Markdown file.");
	return { path, root };
}

/** Full local scope only: the host remains responsible for instructions above cwd. */
async function projectInstructions(root: string, target: string): Promise<InstructionFile[]> {
	const parents = relative(root, dirname(target)).split(sep).filter(Boolean);
	const paths = ["AGENTS.md", ...parents.map((_, i) => [...parents.slice(0, i + 1), "AGENTS.md"].join("/"))];
	const instructions: InstructionFile[] = [];
	let total = 0;
	for (const path of paths) {
		const absolute = resolve(root, path);
		const info = await lstat(absolute).catch((error: NodeJS.ErrnoException) => {
			if (error.code === "ENOENT") return undefined;
			throw error;
		});
		if (!info) { instructions.push({ path, hash: null }); continue; }
		if (!info.isFile() || info.isSymbolicLink()) throw new Error(`Project instructions ${JSON.stringify(path)} must be a regular file without symlink traversal. Focus refused.`);
		await projectPath(root, path);
		if (info.size > MAX_INSTRUCTION_BYTES - total) throw new Error(`Project instructions exceed ${MAX_INSTRUCTION_BYTES} bytes. Focus refuses instead of truncating instructions; use a host workflow that can load them completely.`);
		const bytes = await readFile(absolute);
		total += bytes.length;
		if (total > MAX_INSTRUCTION_BYTES) throw new Error(`Project instructions exceed ${MAX_INSTRUCTION_BYTES} bytes. Focus refuses instead of truncating instructions; use a host workflow that can load them completely.`);
		let text: string;
		try { text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes); }
		catch { throw new Error(`Project instructions ${JSON.stringify(path)} are not valid UTF-8. Focus refused; load the instructions through a compatible host workflow.`); }
		await projectPath(root, path);
		instructions.push({ path, hash: hash(bytes), text });
	}
	return instructions;
}

async function verifyInstructions(selection: Selection): Promise<void> {
	if (!selection.instructions) return;
	try {
		const current = await projectInstructions(selection.root, selection.path);
		if (current.length === selection.instructions.length && current.every((entry, i) => entry.path === selection.instructions![i].path && entry.hash === selection.instructions![i].hash)) return;
	} catch { /* Changed readability, size, encoding and links also invalidate the scope. */ }
	throw new InstructionsChanged("Project instructions changed since focus. Call md_focus to load the current instructions before continuing; no edit was applied.");
}

function withInstructions(payload: IncisePayload, selection: Selection): IncisePayload {
	const instructions = selection.instructions ?? [];
	return { ...payload, instructions: instructions.filter(entry => entry.hash !== null), instruction_scope: instructions.map(({ path, hash }) => ({ path, hash })) };
}

function choose(entries: Array<{ heading: string; ordinal: number }>, input: ToolArguments, summary: string) {
	const heading = input.heading as string | undefined;
	const wanted = heading?.split(" > ");
	const ordinalMatches = entries.filter(entry => input.ordinal === undefined || input.ordinal === entry.ordinal);
	const exact = heading === undefined ? [] : ordinalMatches.filter(entry => entry.heading === heading);
	const matches = exact.length ? exact : ordinalMatches.filter(entry => {
		const parts = entry.heading.split(" > ");
		return !wanted || (parts.length >= wanted.length && wanted.every((part, i) => part === parts[parts.length - wanted.length + i]));
	});
	if (matches.length > 1) throw new TargetChoice(matches);
	if (!matches.length) throw new Error(`Focus does not identify one target. Supply an exact heading and ordinal from these candidates: ${JSON.stringify(entries)}\n${summary}`);
	return { heading: matches[0].heading, ordinal: matches[0].ordinal };
}

/** Item payloads are content, never another Markdown list wrapper. No normalization. */
export function validateLfm3ListText(text: unknown): void {
	if (typeof text === "string" && /^\s*(?:[-+*](?:\s|$)|[0-9]+[.)](?:\s|$)|\[[ xX]\](?:\s|$))/.test(text)) {
		throw new Error("List text starts with a Markdown list or checkbox marker. Supply item content only; use checked for checkbox state. If the marker is intentional literal content, escape its punctuation with a backslash. No edit was applied.");
	}
}

function selectors(a: ToolArguments, prefix: string): Record<string, string> {
	const result: Record<string, string> = Object.create(null);
	for (const suffix of ["", "2"]) {
		const column = a[`${prefix}column${suffix}`], value = a[`${prefix}value${suffix}`];
		if ((column === undefined) !== (value === undefined)) throw new Error("Each filter column needs its matching value; supply both fields or neither.");
		if (column !== undefined) {
			if (Object.hasOwn(result, column as string)) throw new Error("Repeated filter columns are unsupported; do not discard or overwrite a condition.");
			result[column as string] = value as string;
		}
	}
	return result;
}

export class Lfm3Focus {
	private selected?: Selection;
	private pending?: PendingSelection;
	private busy = false;
	private generation = 0;
	private exec: Exec;
	private binary: string;
	constructor(exec: Exec, binary: string) { this.exec = exec; this.binary = binary; }
	reset(): void { this.selected = undefined; this.pending = undefined; this.generation++; }
	/** Discard an idle binding before a host can reject a new focus attempt. */
	resetIfIdle(): boolean { if (this.busy) return false; this.reset(); return true; }
	get focused(): boolean { return this.selected !== undefined; }
	get awaitingSelection(): boolean { return this.pending !== undefined; }

	focusTool(cwd: string): FocusTool {
		const schema = parameters({ path: { ...string, description: "Discovered Markdown file path, relative to this project." },
			kind: { type: "string", enum: ["list", "table", "section", "frontmatter"] },
			heading: { ...string, description: "Exact target heading; omit only when the file has one target of this kind." },
			ordinal: { type: "integer", minimum: 0 } }, ["path", "kind"]);
		return { name: "md_focus", description: "Inspect and select one Markdown list, table, section or frontmatter block. Discover the file through the wiki index first. The host binds the path, exact target and source hash, then offers short flat tools. If several targets match, choose one with focus_select; do not repeat md_focus. Focus again for each additional edit or different file.",
			parameters: schema, execute: async (input, signal) => {
				return this.exclusive(async () => {
					if (this.pending) throw new Error("Target choice is pending. Call focus_select with one returned candidate; no target is selected yet. Use incise_standard to abandon this focus for an unsupported operation.");
					this.reset(); const generation = this.generation;
					const args = validate(schema, input);
					const location = await projectPath(cwd, args.path as string);
					return withFileMutationQueue(location.path, async () => {
						const kind = args.kind as Kind;
						if (kind === "frontmatter" && (args.heading !== undefined || args.ordinal !== undefined)) throw new Error("Frontmatter has no heading or ordinal; omit both fields.");
						const instructions = await projectInstructions(location.root, location.path);
						const first = await this.invoke({ ...location, hash: "", kind, instructions }, { list: "lists", table: "tables", section: "outline", frontmatter: "keys" }[kind], {}, false, signal);
						if (typeof first.hash !== "string" || !/^[a-f0-9]{64}$/.test(first.hash)) throw new Error("Inspection returned no valid source hash; focus refused.");
						const selected: Selection = { ...location, kind, hash: first.hash, instructions };
						if (kind !== "frontmatter") {
							const text = String(first.text ?? "");
							const entries = kind === "list" ? parseListSummary(text) : kind === "table" ? parseTableSummary(text) : parseOutline(text).map(e => ({ heading: e.path, ordinal: 0 }));
							try { selected.address = choose(entries, args, text); }
							catch (error) {
								if (!(error instanceof TargetChoice)) throw error;
								if (hash(await readFile(selected.path)) !== selected.hash || generation !== this.generation) throw new Error("Source or request changed during inspection. Focus again.");
								const candidates = error.entries.map((entry, i) => ({ id: `target_${generation}_${i + 1}`, heading: entry.heading, ordinal: entry.ordinal }));
								this.pending = { selection: selected, first, generation, candidates };
								return withInstructions({ ...first, candidates, text: `No target selected. Call focus_select once with the candidate matching the original request. Candidates: ${JSON.stringify(candidates)}\n${text}` }, selected);
							}
						}
						return this.inspectTarget(selected, first, generation, signal);
					});
				});
			} };
	}

	selectionTool(cwd: string): FocusTool {
		const pending = this.pending;
		const schema = parameters({ candidate: { ...string, ...(pending ? { enum: pending.candidates.map(c => c.id) } : {}), description: "Copy one candidate ID returned by md_focus, matching every constraint in the original request." } });
		return { name: "focus_select", description: "Choose one inspected Markdown target. This only selects and reads; it does not edit. Copy a candidate ID from md_focus. Ask the user if the original request cannot distinguish the candidates.", parameters: schema,
			execute: (input, signal) => this.exclusive(async () => {
				if (!pending || pending !== this.pending) throw new Error("No current target choice. Call md_focus first.");
				const args = validate(schema, input);
				const candidate = pending.candidates.find(c => c.id === args.candidate)!;
				try {
					if (await realpath(cwd) !== pending.selection.root) throw new Error("Project changed since inspection. Focus again in the current project.");
					return await withFileMutationQueue(pending.selection.path, async () => {
						if (pending !== this.pending) throw new Error("This target choice belongs to an earlier request; focus again.");
						return this.inspectTarget({ ...pending.selection, address: { heading: candidate.heading, ordinal: candidate.ordinal } }, pending.first, pending.generation, signal);
					});
				} catch (error) { if (pending === this.pending) this.reset(); throw error; }
			}) };
	}

	tools(): FocusTool[] {
		if (this.pending) return [this.selectionTool(this.pending.selection.root)];
		const s = this.selected;
		if (!s) return [];
		const tools: FocusTool[] = [];
		const binding = `Bound file: ${JSON.stringify(relative(s.root, s.path).split(sep).join("/"))}; ${s.kind === "frontmatter" ? "YAML frontmatter" : `${s.kind} target: ${JSON.stringify(s.address)}`}. A successful write consumes this focus.`;
		const add = (name: string, description: string, properties: Properties, required: string[], operation: string,
			build: (a: ToolArguments) => ToolArguments, write = true) => {
			const schema = parameters(properties, required);
			tools.push({ name: `focus_${name}`, description: `${description} ${binding}`, parameters: schema,
				execute: async (input, signal) => this.exclusive(async () => {
					if (s !== this.selected) throw new Error("This target is no longer focused. Call md_focus for the next requested operation.");
					const a = validate(schema, input);
					const args = build(a);
					return withFileMutationQueue(s.path, async () => {
						if (s !== this.selected) throw new Error("Focus changed while this call waited; focus again.");
						try {
							const result = await this.invoke(s, operation, args, write, signal);
							if (write && s === this.selected) this.reset();
							const paths = s.instructions?.filter(entry => entry.hash !== null).map(entry => entry.path);
							return write && paths?.length ? { ...result, description: `${result.description ?? ""} Complete any remaining requested steps and required project follow-ups from ${JSON.stringify(paths)} before replying.` } : result;
						} catch (error) {
							if (s === this.selected && (error instanceof InstructionsChanged || hash(await readFile(s.path).catch(() => Buffer.alloc(0))) !== s.hash)) this.reset();
							throw error;
						}
					});
				}) });
		};
		const address = { [s.kind]: s.kind === "section" ? { path: s.address!.heading, ordinal: s.address!.ordinal } : s.address };
		if (s.kind === "list") {
			add("list_append", "Append exactly one requested list item, preserving list style and nesting. Supply content only, without a list or checkbox marker; use checked for its state.", { text: string, checked: boolean, after: string }, ["text"], "list-add-item", a => { validateLfm3ListText(a.text); return { ...address, ...a }; });
			add("list_remove", "Remove exactly one item matching the full existing text. Ambiguous matches refuse.", { match: string }, ["match"], "list-remove-item", a => ({ ...address, ...a }));
			add("list_check", "Set one existing checkbox to the requested state. Copy its complete item text.", { match: string, checked: boolean }, ["match", "checked"], "list-set-checked", a => ({ ...address, ...a }));
		}
		if (s.kind === "table") {
			const column: Property = { type: "string", enum: s.columns };
			const match = { match_column: column, match_value: string, match_column2: column, match_value2: string };
			add("table_rows", "Read exact rows and counts. Optional equality filters are ANDed; zero or multiple matches are valid answers. Preserve all returned cells and counts.",
				{ column, value: string, column2: column, value2: string }, [], "rows", a => ({ ...address, filter: selectors(a, "") }), false);
			add("table_update", "Update one cell in exactly one matching row. Additional match fields disambiguate rows; never drop a requested constraint.",
				{ ...match, column, value: string }, ["match_column", "match_value", "column", "value"], "table-update-cell", a => ({ ...address, where: selectors(a, "match_"), column: a.column, value: a.value }));
			add("table_delete", "Delete exactly one matching row, refusing ambiguous matches.", match, ["match_column", "match_value"], "table-delete-row", a => ({ ...address, where: selectors(a, "match_") }));
			const fields: Properties = Object.fromEntries(s.columns!.map((c, i) => [`cell${i + 1}`, { type: "string", description: `Exact value for column ${JSON.stringify(c)}.` }]));
			add("table_add", "Append one requested row. Supply every cell in source column order, using the project's convention for unknown values.", fields, Object.keys(fields), "table-add-row", a => ({ ...address, values: s.columns!.map((_, i) => a[`cell${i + 1}`]) }));
			add("table_realign", "Realign only the selected table's padding when the user authorized this repair.", {}, [], "table-realign", () => address);
		}
		if (s.kind === "frontmatter") {
			for (const type of ["string", "integer", "boolean"] as const) add(`frontmatter_${type}`, `Set one exact YAML frontmatter key to a ${type} value. Container replacement is refused by Incise.`,
				{ key: string, value: { type } }, ["key", "value"], "frontmatter-set", a => a);
			add("frontmatter_clear", "Set one exact YAML key to null, retaining the key.", { key: string }, ["key"], "frontmatter-set", a => ({ key: a.key, value: null, must_exist: true }));
			add("frontmatter_delete", "Delete one exact YAML key only when the user requested its removal.", { key: string }, ["key"], "frontmatter-delete", a => a);
		}
		if (s.kind === "section") {
			add("section_append", "Append the requested text to the selected section without replacing its existing body or children.", { text: string }, ["text"], "section-append", a => ({ ...address, ...a }));
			add("section_rename", "Rename the selected heading, retaining its body and children.", { heading: string }, ["heading"], "section-rename", a => ({ ...address, ...a }));
			add("section_insert", "Insert one requested section relative to the selected anchor. Add further children with another focus and insert.",
				{ heading: string, text: string, position: { type: "string", enum: ["before", "after", "first-child", "last-child"] } }, ["heading", "position"], "section-insert", a => ({ ...address, ...a }));
			add("section_replace", "Replace the selected section's entire body only when requested; children are retained. Confirm intentional body replacement.",
				{ text: string, confirm: { type: "boolean", enum: [true] } }, ["text", "confirm"], "section-replace-body", a => ({ ...address, text: a.text, overwrite: true }));
			add("section_delete", "Delete the selected complete subtree only when explicitly requested. Confirm removal of all descendants.",
				{ confirm: { type: "boolean", enum: [true] } }, ["confirm"], "section-delete", () => ({ ...address, subtree: true }));
			add("section_level", "Move the selected heading and its complete subtree to the requested level.", { level: { type: "integer", minimum: 1, maximum: 6 } }, ["level"], "section-set-level", a => ({ ...address, ...a, subtree: true }));
		}
		return tools;
	}

	private async inspectTarget(selected: Selection, first: IncisePayload, generation: number, signal?: AbortSignal): Promise<IncisePayload> {
		await projectPath(selected.root, selected.path);
		const { kind } = selected;
		let detail = first;
		if (kind === "list" || kind === "table") detail = await this.invoke(selected, kind === "list" ? "items" : "rows", { [kind]: selected.address }, false, signal);
		if (kind === "table") {
			const report = detail.rows as { columns?: unknown; total?: number };
			const columns = report?.columns;
			if (!Array.isArray(columns) || !columns.length || !columns.every(c => typeof c === "string") || new Set(columns).size !== columns.length) throw new Error("Table columns are not uniquely addressable; focus refused.");
			selected.columns = columns;
			detail = { ...detail, rows: undefined, text: `Selected table ${JSON.stringify(selected.address)} with columns ${JSON.stringify(columns)} and ${report.total} source rows. Use focus_table_rows for exact rows and counts, or the requested semantic edit tool.` };
		}
		if (detail.hash !== first.hash || hash(await readFile(selected.path)) !== first.hash) throw new Error("Source changed during inspection. Focus again before editing.");
		await verifyInstructions(selected);
		if (generation !== this.generation) throw new Error("This focus belongs to an earlier request; focus again.");
		this.pending = undefined;
		this.selected = selected;
		const text = kind === "list" ? `Selected list ${JSON.stringify(selected.address)}. Use focus_list_check to change a checkbox, focus_list_append to add one item, or focus_list_remove to remove one item. Copy item content without Markdown markers.\n${JSON.stringify(detail.list)}` : detail.text;
		return withInstructions({ ...detail, focus: { kind, target: selected.address, path: selected.path }, text }, selected);
	}

	private async exclusive<T>(fn: () => Promise<T>): Promise<T> {
		if (this.busy) throw new Error("A focus operation is already running. Wait for its result before the next call.");
		this.busy = true;
		try { return await fn(); } finally { this.busy = false; }
	}

	private async invoke(s: Selection, operation: string, args: ToolArguments, write: boolean, signal?: AbortSignal): Promise<IncisePayload> {
		await projectPath(s.root, s.path);
		await verifyInstructions(s);
		if (s.hash && hash(await readFile(s.path)) !== s.hash) throw new Error("Source changed since focus. Call md_focus to inspect the current file; no edit was applied.");
		const argv = [operation, s.path];
		if (Object.keys(args).length) argv.push("--args", JSON.stringify(args));
		if (write) argv.push("--if-match", s.hash);
		if (write && s !== this.selected) throw new Error("This target belongs to an earlier focus; no edit was applied.");
		const result = await runIncise(this.exec, this.binary, argv, signal);
		if (result.code !== 0 || result.payload.ok === false) throw processError(result);
		if (!write && s.hash && (result.payload.hash !== s.hash || hash(await readFile(s.path)) !== s.hash)) throw new Error("Source changed during the read. Focus again; this result was not accepted.");
		if (!write) await verifyInstructions(s);
		return result.payload;
	}
}
