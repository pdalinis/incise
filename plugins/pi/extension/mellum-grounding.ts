import { resolve } from "node:path";
import { stat } from "node:fs/promises";
import { parseLevelOutline } from "./literal-binding.ts";
import { extractMarkdownPath, parseListSummary, type ListItem } from "./minicpm-list.ts";
import { mellumActionTools } from "./mellum-tools.ts";
import { parseTableSummary } from "./safe-routed.ts";
import { runIncise, type Exec, type IncisePayload } from "./runner.ts";
import type { ToolSchema } from "./schemas.ts";
import { mellumTaskInsertionRequested } from "./mellum-arguments.ts";
import { leadingSectionDeletion, isRootOrderedList } from "./mellum-owned-text.ts";
import { requestedAppendScopes } from "./mellum-section-scope.ts";
import { taskClearMeaning, preservesSurvivingNumbers, MellumIntentClarification } from "./mellum-intent-veto.ts";
import { policyAllowsTool } from "./request-policy.ts";

type ObjectSchema = Record<string, any>;
interface Address { heading: string; ordinal: number }
interface Listed extends Address { items: ListItem[]; rootOrdered?: boolean }
interface Rows extends Address { columns: string[]; rows: string[][] }
interface Snapshot {
	path: string; hash: string;
	sections?: Array<Address & { level: number }>;
	lists?: Listed[];
	tables?: Rows[];
	frontmatter?: unknown;
}

const unique = (values: string[]) => [...new Set(values)];
const addressSchema = (entry: Address, requireOrdinal = false) => ({ type: "object",
	properties: { heading: { type: "string", enum: [entry.heading] }, ordinal: { type: "integer", enum: [entry.ordinal] } },
	required: requireOrdinal ? ["heading", "ordinal"] : ["heading"], additionalProperties: false });
function sectionAddresses(entries: Address[]): ObjectSchema {
	const byHeading = new Map<string,number[]>();
	for (const entry of entries) byHeading.set(entry.heading,[...(byHeading.get(entry.heading) ?? []),entry.ordinal]);
	const singles = [...byHeading].filter(([,ordinals]) => ordinals.length === 1);
	const schemas: ObjectSchema[] = [];
	if (singles.length) schemas.push({ type: "object", properties: {
		heading: { type: "string", enum: singles.map(([heading]) => heading) }, ordinal: { type: "integer", enum: [0] },
	},required:["heading"],additionalProperties:false });
	for (const [heading,ordinals] of byHeading) if (ordinals.length > 1) schemas.push({ type:"object",properties:{
		heading:{type:"string",enum:[heading]},ordinal:{type:"integer",enum:ordinals},
	},required:["heading","ordinal"],additionalProperties:false });
	return schemas.length === 1 ? schemas[0] : {oneOf:schemas};
}

/** Private, exact-model schema narrowing. It never selects an operation or repairs arguments. */
export class MellumGrounding {
	private requestedPath?: string;
	private snapshot?: Snapshot;
	private offered = new Map<string, { path: string; hash: string }>();
	private staleRequest = false;
	private staleFamily?: string;
	private preloadAttempted = false;
	private mayPreload = true;
	private taskInsertionRequested = false;
	private requestText = "";
	private clarification?: MellumIntentClarification;
	private readonly operations: ReturnType<typeof mellumActionTools>;

	constructor(measured: readonly ToolSchema[]) { this.operations = mellumActionTools(measured); }

	reset(prompt: string, cwd: string): void {
		const path = extractMarkdownPath(prompt);
		const newPath = path ? resolve(cwd, path) : undefined;
		const held = this.clarification;
		const choice = prompt.trim().replace(/^in\s+`[^`]+`\s*:\s*/i, "");
		const resolves = held?.kind === "task-clear"
			? /^(?:please\s+)?(?:uncheck|delete|remove)\b/i.test(choice)
			: /^(?:please\s+)?allow\s+renumbering\b/i.test(choice) ||
				(/^(?:please\s+)?(?:delete|remove)\b/i.test(choice) &&
				 /\brenumber\s+(?:the\s+)?surviving\b/i.test(choice) && !/\b(?:not|never|without)\b|don['’]t/i.test(choice));
		const keepHold = held && (!newPath || newPath === this.requestedPath) && !resolves;
		this.requestedPath = newPath ?? (held ? this.requestedPath : undefined);
		this.snapshot = undefined;
		this.offered.clear();
		this.staleRequest = false;
		this.staleFamily = undefined;
		this.preloadAttempted = false;
		this.taskInsertionRequested = mellumTaskInsertionRequested(prompt);
		this.requestText = prompt;
		this.clarification = keepHold ? held : undefined;
		this.mayPreload = !/\b(?:do\s+not|don['’]t|never)\s+(?:read|inspect|open|access)\b|\bwithout\s+(?:reading|inspecting|opening|accessing)\b/i.test(prompt);
	}

	/** One bounded, read-only snapshot before an unbound operation choice. */
	async preload(payload: unknown, exec: Exec, binary: string): Promise<void> {
		if (this.preloadAttempted || !this.requestedPath || !this.mayPreload || !payload || typeof payload !== "object") return;
		const tools = (payload as Record<string,unknown>).tools;
		if (!Array.isArray(tools) || tools.some(t => String(t?.function?.name ?? "").endsWith("_target")) ||
			!tools.some(t => this.operations.some(op => [op.schema.name,op.baseName].includes(t?.function?.name)))) return;
		this.preloadAttempted = true;
		try {
			const info = await stat(this.requestedPath);
			if (!info.isFile() || info.size > 262_144) return;
			const names = ["outline","lists","tables","keys"];
			const reports = await Promise.all(names.map(name => runIncise(exec,binary,[name,this.requestedPath!])));
			if (reports.some(r => r.code !== 0 || r.payload.ok === false || r.payload.hash !== reports[0].payload.hash)) return;
			for (let i=0;i<reports.length;i++) await this.reader(names[i],reports[i].payload,exec,binary);
		} catch {
			// A failed optional read never authorizes an edit or creates a retry loop.
			this.snapshot = undefined;
		}
	}

	private accept(payload: IncisePayload): Snapshot | undefined {
		if (!this.requestedPath || typeof payload.path !== "string" || resolve(payload.path) !== this.requestedPath ||
			typeof payload.hash !== "string" || !/^[0-9a-f]{64}$/.test(payload.hash)) return;
		if (this.snapshot?.hash !== payload.hash) this.snapshot = { path: this.requestedPath, hash: payload.hash };
		return this.snapshot;
	}

	private rows(payload: IncisePayload, ordinal = 0): void {
		if (!Number.isInteger(ordinal) || ordinal < 0) return;
		const value = payload.rows as Record<string, unknown> | undefined;
		if (!value || typeof value.heading !== "string" || !Array.isArray(value.columns) || !value.columns.length ||
			!value.columns.every(c => typeof c === "string") || !Array.isArray(value.rows) ||
			value.rows.length !== value.total || value.matched !== value.total || value.rows.length > 256 ||
			!value.rows.every(row => Array.isArray(row) && row.length === (value.columns as unknown[]).length && row.every(c => typeof c === "string"))) return;
		const state = this.accept(payload);
		if (!state) return;
		const entry: Rows = { heading: value.heading, ordinal, columns: value.columns as string[], rows: value.rows as string[][] };
		const tables = state.tables ?? [], index = tables.findIndex(t => t.heading === entry.heading && t.ordinal === ordinal);
		state.tables = index < 0 ? [...tables,entry] : tables.map((t,i) => i === index ? entry : t);
	}

	/** Reader packets remain actual CLI outputs; the model view removes indentation inference. */
	async reader(name: string, payload: IncisePayload, exec: Exec, binary: string, signal?: AbortSignal,
		args?: Record<string,unknown>): Promise<IncisePayload> {
		name = ({ outline: "md_outline", lists: "md_lists", tables: "md_tables", rows: "table_get", items: "list_get" } as Record<string,string>)[name] ?? name;
		const state = this.accept(payload);
		if (!state) return payload;
		if (name === "md_outline") {
			const entries = parseLevelOutline(String(payload.text ?? ""));
			if (!entries?.length || entries.length > 256) return payload;
			const counts = new Map<string, number>();
			state.sections = entries.map(e => { const ordinal = counts.get(e.path) ?? 0; counts.set(e.path, ordinal + 1);
				return { heading: e.path, ordinal, level: e.level }; });
			return { ...payload, text: "Actual Incise section addresses (each path is complete; entries are not a chain):\n" +
				JSON.stringify({ path: state.path, hash: state.hash, sections: state.sections }), grounding: { readers: ["outline"], hash: state.hash } };
		}
		if (name === "md_lists") {
			const entries = parseListSummary(String(payload.text ?? ""));
			if (!entries.length || entries.length > 16) return payload;
			const reports = await Promise.all(entries.map(entry => runIncise(exec,binary,
				["items",state.path,"--args",JSON.stringify({ list: { heading: entry.heading, ordinal: entry.ordinal } })],signal)));
			const lists: Listed[] = [];
			for (let i = 0; i < reports.length; i++) {
				const report = reports[i], list = report.payload.list as Listed | undefined;
				if (report.code !== 0 || report.payload.ok === false || report.payload.hash !== state.hash ||
					!list || list.heading !== entries[i].heading || list.ordinal !== entries[i].ordinal ||
					!Array.isArray(list.items) || list.items.length > 256 || !list.items.every(item =>
						typeof item.text === "string" && Number.isInteger(item.depth) && item.depth >= 0 &&
						(item.parent === null || Number.isInteger(item.parent)) && (item.checked === null || typeof item.checked === "boolean"))) return payload;
				lists.push({...list,rootOrdered:isRootOrderedList(String(payload.text ?? ""),entries[i])});
			}
			if (JSON.stringify(lists).length > 24_000) return payload;
			state.lists = lists;
			return { ...payload, text: "Actual Incise lists and exact item text; copy text without markers or extra punctuation:\n" +
				JSON.stringify({ path: state.path, hash: state.hash, lists }),
				grounding: { readers: ["lists", ...reports.map(() => "items")], hash: state.hash, reports: reports.map(r => r.payload) } };
		}
		if (name === "md_tables") {
			const entries = parseTableSummary(String(payload.text ?? ""));
			if (!entries.length || entries.length > 16) return payload;
			const reports = await Promise.all(entries.map(entry => runIncise(exec,binary,
				["rows",state.path,"--args",JSON.stringify({ table: { heading: entry.heading, ordinal: entry.ordinal } })],signal)));
			if (reports.some(r => r.code !== 0 || r.payload.ok === false || r.payload.hash !== state.hash) ||
				JSON.stringify(reports.map(r => r.payload.rows)).length > 24_000) return payload;
			for (let i = 0; i < reports.length; i++) this.rows(reports[i].payload,entries[i].ordinal);
			return { ...payload, text: String(payload.text ?? "") + "\nExact source-spelled table cells for selectors:\n" +
				JSON.stringify(state.tables ?? []), grounding: { readers: ["tables", ...reports.map(() => "rows")], hash: state.hash,
					reports: reports.map(r => r.payload) } };
		}
		if (name === "table_get") this.rows(payload,Number((args?.table as Record<string,unknown> | undefined)?.ordinal ?? 0));
		if (name === "keys" && payload.frontmatter) state.frontmatter = payload.frontmatter;
		if (name === "list_get") {
			const list = payload.list as Listed | undefined;
			if (list && typeof list.heading === "string" && Number.isInteger(list.ordinal) && Array.isArray(list.items) &&
				list.items.length <= 256 && list.items.every(item => typeof item.text === "string")) {
				const lists=state.lists ?? [],index=lists.findIndex(l => l.heading===list.heading && l.ordinal===list.ordinal);
				state.lists=index<0 ? [...lists,list] : lists.map((l,i)=>i===index ? {...list,rootOrdered:l.rootOrdered}:l);
			}
		}
		return payload;
	}

	changed(path: string, hash: string): void {
		if (this.snapshot?.path === resolve(path) && this.snapshot.hash !== hash) {
			this.snapshot = undefined;
			this.preloadAttempted = false;
		}
	}

	/** Actual write inspection must agree with the snapshot offered to the model. */
	guard(name: string, path: string, hash: string, operation?: string, args?: Record<string,unknown>): void {
		if (this.clarification) throw this.clarification;
		const offered = this.offered.get(name);
		if (this.staleRequest || (offered && (resolve(path) !== offered.path || hash !== offered.hash))) {
			this.snapshot = undefined;
			this.staleRequest = true;
			this.staleFamily ??= name.split("_")[0];
			throw new Error("The file or its bytes changed after the grounded tool schema was offered. No edit was attempted. Inspect the requested file again with the Incise readers before retrying.");
		}
		if (this.snapshot?.path === resolve(path) && this.snapshot.hash === hash) {
			if (preservesSurvivingNumbers(this.requestText) && this.snapshot.lists?.some(list=>list.rootOrdered)) {
				this.clarification=new MellumIntentClarification("The inspected file contains an ordered list, and this request explicitly preserves existing numbers of surviving entries. Incise list edits renumber automatically, so do not silently change those labels or reconstruct the list. Ask whether consecutive renumbering is acceptable. A new explicit user request is required before any write. No edit was attempted.", "number-labels");
				throw this.clarification;
			}
			if (["list-remove-item","list-set-checked","list-add-item"].includes(operation ?? "")) {
				const address=args?.list,heading=typeof address==="string"?address:(address as Address|undefined)?.heading;
				const ordinal=typeof address==="object"&&address?(address as Address).ordinal:undefined;
				const lists=this.snapshot.lists?.filter(list=>typeof heading==="string"&&(list.heading===heading||list.heading.endsWith(" > "+heading))&&(ordinal===undefined||list.ordinal===ordinal));
				const text=operation==="list-add-item"?args?.text:args?.match,items=lists?.length===1?lists[0].items.filter(item=>item.text===text&&typeof item.checked==="boolean"):undefined;
				const meaning=items?.length===1?taskClearMeaning(this.requestText,items[0].text):undefined;
				if (meaning==="ambiguous") {
					this.clarification=new MellumIntentClarification("Clear is ambiguous for this inspected checkbox: it may mean uncheck the task or delete the item. Ask which action the user wants. A new explicit user request is required before any write. No edit was attempted.", "task-clear", {heading:lists![0].heading,ordinal:lists![0].ordinal,item:items![0].text});
					throw this.clarification;
				}
				if (meaning==="state"&&(operation!=="list-set-checked"||args?.checked!==false))
					throw new Error("Clearing this checkbox requests an unchecked state, not deleting or duplicating its item. Use list_set_checked with checked:false and the actual inspected item. No edit was attempted.");
				if (meaning==="remove"&&operation!=="list-remove-item")
					throw new Error("This request explicitly removes the inspected item. Changing its checkbox or adding a duplicate does not remove it. Use list_remove_item. No edit was attempted.");
			}
		}
		if (operation === "list-add-item" && args?.checked !== undefined && !this.taskInsertionRequested &&
			this.snapshot?.path === resolve(path) && this.snapshot.hash === hash) {
			const address = args.list;
			const heading = typeof address === "string" ? address : (address as Address | undefined)?.heading;
			const ordinal = typeof address === "object" && address ? (address as Address).ordinal : undefined;
			const lists = this.snapshot.lists?.filter(list => typeof heading === "string" &&
				(list.heading === heading || list.heading.endsWith(" > " + heading)) && (ordinal === undefined || list.ordinal === ordinal));
			if (lists?.length === 1 && lists[0].items.length && lists[0].items.every(item => item.checked === null))
				throw new Error("The inspected target is a plain list and this request does not ask for a task checkbox. Omit checked entirely; checked:false creates an unchecked task. No edit was attempted.");
		}
		if (operation === "section-append" && this.snapshot?.path === resolve(path) && this.snapshot.hash === hash) {
			const sections = this.snapshot.sections ?? [], scopes = requestedAppendScopes(this.requestText,sections), address = args?.section;
			const heading = typeof address === "string" ? address : (address as Address & {path?:string} | undefined)?.path ?? (address as Address | undefined)?.heading;
			const ordinal = typeof address === "object" && address ? (address as Address).ordinal : undefined;
			const actual = sections.filter(section => typeof heading === "string" &&
				(section.heading === heading || section.heading.endsWith(" > " + heading)) && (ordinal === undefined || section.ordinal === ordinal));
			if (scopes?.size && actual.length === 1 && !scopes.has(actual[0].heading))
				throw new Error("This append target is outside the explicit section destinations in the request. Inspect md_outline and address the requested section itself, not the document heading or an ancestor. No edit was attempted.");
		}
		if (operation === "section-rename" && this.snapshot?.path === resolve(path) && this.snapshot.hash === hash) {
			const title = args?.heading ?? args?.new_heading, address = args?.section;
			const heading = typeof address === "string" ? address : (address as Address & {path?:string} | undefined)?.path ?? (address as Address | undefined)?.heading;
			const ordinal = typeof address === "object" && address ? (address as Address).ordinal : undefined;
			const found = this.snapshot.sections?.filter(section => typeof heading === "string" &&
				(section.heading === heading || section.heading.endsWith(" > " + heading)) && (ordinal === undefined || section.ordinal === ordinal));
			if (typeof title === "string" && found?.length === 1) {
				const parent = found[0].heading.split(" > ").slice(0,-1).join(" > ");
				const supplied = this.requestText.includes(title) || [...this.requestText.matchAll(/"(?:[^"\\]|\\.)*"/g)].some(match => {
					try { return JSON.parse(match[0]) === title; } catch { return false; }
				});
				if (parent && title.toLowerCase().startsWith(parent.toLowerCase() + " > ") && !supplied)
					throw new Error("The replacement heading contains the inspected ancestor address. Supply only the requested new heading text; ancestors belong in section.heading. An ancestor path may be literal title text only when the user supplies that exact literal. No edit was attempted.");
			}
		}
		if (operation === "section-delete" && this.snapshot?.path === resolve(path) && this.snapshot.hash === hash) {
			const requested = leadingSectionDeletion(this.requestText), address = args?.section;
			const heading = typeof address === "string" ? address : (address as Address & {path?:string} | undefined)?.path ?? (address as Address | undefined)?.heading;
			const ordinal = typeof address === "object" && address ? (address as Address).ordinal : undefined;
			const matches = (path:string,wanted:string) => { const p=path.split('>').map(s=>s.trim().toLowerCase()),w=wanted.split('>').map(s=>s.trim().toLowerCase());return p.length>=w.length&&w.every((s,i)=>s===p[p.length-w.length+i]); };
			const expected = requested ? this.snapshot.sections?.filter(s=>matches(s.heading,requested)) : undefined;
			const actual = typeof heading === "string" ? this.snapshot.sections?.filter(s=>matches(s.heading,heading)&&(ordinal===undefined||s.ordinal===ordinal)) : undefined;
			if (expected?.length === 1 && actual?.length === 1 && expected[0].heading !== actual[0].heading)
				throw new Error("This deletion target does not match the single explicit section path in the request. Do not delete its parent or another section. Copy the actual requested path from md_outline. No edit was attempted.");
		}
	}

	clarificationPending(): string | undefined { return this.clarification?.message; }

	/** One inspection selection after a real stale refusal; never retry a write. */
	staleReadRequest(payload: unknown): Record<string,unknown> | undefined {
		if (!this.staleFamily || !this.mayPreload || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
		const request = payload as Record<string,unknown>;
		if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
		if (!Array.isArray(request.tools)) return;
		const fallback = ({table:"md_tables",list:"md_lists",section:"md_outline"} as Record<string,string>)[this.staleFamily];
		const name = ["read",fallback].find(name => name && (request.tools as any[]).some(tool =>
			tool?.type === "function" && tool.function?.name === name));
		if (!name) return;
		this.staleFamily = undefined;
		return {...request,tool_choice:{type:"function",function:{name}}};
	}

	private variants(operation: ReturnType<typeof mellumActionTools>[number], base: boolean): { schemas: ObjectSchema[]; grounded: boolean } {
		const initial = structuredClone(operation.schema.parameters) as ObjectSchema;
		if (operation.action === "rename" && initial.properties.new_heading) initial.properties.new_heading = {
			...initial.properties.new_heading, description: "Only the new heading's literal text. Ancestor paths identify the old target in section.heading; do not copy them into the replacement text unless explicitly requested as literal title content." };
		if (operation.schema.name === "list_add_item") initial.properties.text = {
			...initial.properties.text,pattern:"^[^\\r\\n]+$",description:"One new item's unmarked single-line content. Never reproduce existing list items, numbering or checkbox markers." };
		if (base) { initial.properties.action = { type: "string", enum: [operation.action] }; initial.required.push("action"); }
		const state = this.snapshot;
		if (!state) return { schemas: [initial], grounded: false };
		if (operation.baseName === "section_edit" && state.sections?.length) {
			const scopes = operation.action === "append" ? requestedAppendScopes(this.requestText,state.sections) : undefined;
			initial.properties.section = sectionAddresses(scopes ? state.sections.filter(section=>scopes.has(section.heading)) : state.sections);
			return { grounded:true,schemas:[initial] };
		}
		if (operation.baseName === "list_edit" && state.lists?.length) {
			return { grounded: true, schemas: state.lists.map(list => {
				const schema = structuredClone(initial); schema.properties.list = addressSchema(list,state.lists!.filter(l => l.heading === list.heading).length > 1);
				if (operation.action === "add-item" && !this.taskInsertionRequested && list.items.length && list.items.every(item => item.checked === null))
					delete schema.properties.checked;
				const items = unique(list.items.map(item => item.text));
				for (const key of ["match","after"]) if (schema.properties[key] && items.length)
					schema.properties[key] = { ...schema.properties[key], enum: items };
				return schema;
			}) };
		}
		if (operation.baseName === "table_edit" && state.tables?.length) {
			return { grounded: true, schemas: state.tables.map(table => {
				const schema = structuredClone(initial); schema.properties.table = addressSchema(table,state.tables!.filter(t => t.heading === table.heading).length > 1);
				if (schema.properties.column) schema.properties.column = { ...schema.properties.column, enum: table.columns };
				if (operation.action === "add-row") schema.properties.values = { ...schema.properties.values,
					minItems:table.columns.length,maxItems:table.columns.length,
					description:"Bare cell values in the actual table column order: "+JSON.stringify(table.columns)+". Supply values only, without column labels." };
				if (schema.properties.where && table.rows.length && unique(table.columns).length === table.columns.length) {
					schema.properties.where = { type: "object", minProperties: 1, additionalProperties: false,
						properties: Object.fromEntries(table.columns.map((column,i) => [column,
							{ type: "string", enum: unique(table.rows.map(row => row[i])) }])) };
				}
				return schema;
			}) };
		}
		return { schemas: [initial], grounded: false };
	}

	narrow(payload: unknown): Record<string,unknown> | undefined {
		this.offered.clear();
		this.staleRequest = false;
		if (!payload || typeof payload !== "object" || Array.isArray(payload)) return;
		const request = payload as Record<string,unknown>;
		if (!Array.isArray(request.tools)) return;
		if (this.clarification) return {...request,tools:request.tools.filter(tool=>tool?.type==="function"&&policyAllowsTool(tool.function?.name,undefined))};
		let changed = false;
		const tools = request.tools.map(tool => {
			if (tool?.type !== "function" || !tool.function || typeof tool.function.name !== "string") return tool;
			const name = tool.function.name;
			const operations = this.operations.filter(op => op.baseName === name || op.schema.name === name);
			if (!operations.length) return tool;
			const variants = operations.map(op => this.variants(op,op.baseName === name));
			const schemas = variants.flatMap(v => v.schemas);
			// Never create an unbounded cross-product for large documents.
			if (schemas.length > 256 || JSON.stringify(schemas).length > 128_000) return tool;
			if (variants.some(v => v.grounded) && this.snapshot) this.offered.set(name,{ path: this.snapshot.path, hash: this.snapshot.hash });
			changed = true;
			return { ...tool, function: { ...tool.function, parameters: schemas.length === 1 ? schemas[0] : { type:"object",oneOf: schemas } } };
		});
		if (!changed) return;
		return { ...request,tools };
	}
}
