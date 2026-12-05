import { resolve } from "node:path";
import { parseLevelOutline } from "./literal-binding.ts";
import { extractMarkdownPath, parseListSummary, type ListItem } from "./minicpm-list.ts";
import { mellumActionTools } from "./mellum-tools.ts";
import { parseTableSummary } from "./safe-routed.ts";
import { runIncise, type Exec, type IncisePayload } from "./runner.ts";
import type { ToolSchema } from "./schemas.ts";

type ObjectSchema = Record<string, any>;
interface Address { heading: string; ordinal: number }
interface Listed extends Address { items: ListItem[] }
interface Rows extends Address { columns: string[]; rows: string[][] }
interface Snapshot {
	path: string; hash: string;
	sections?: Array<Address & { level: number }>;
	lists?: Listed[];
	tables?: Rows[];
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
	private readonly operations: ReturnType<typeof mellumActionTools>;

	constructor(measured: readonly ToolSchema[]) { this.operations = mellumActionTools(measured); }

	reset(prompt: string, cwd: string): void {
		const path = extractMarkdownPath(prompt);
		this.requestedPath = path ? resolve(cwd, path) : undefined;
		this.snapshot = undefined;
		this.offered.clear();
		this.staleRequest = false;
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
		state.tables = [...(state.tables ?? []).filter(t => t.heading !== entry.heading || t.ordinal !== ordinal), entry];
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
				lists.push(list);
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
		if (name === "list_get") {
			const list = payload.list as Listed | undefined;
			if (list && typeof list.heading === "string" && Number.isInteger(list.ordinal) && Array.isArray(list.items) &&
				list.items.length <= 256 && list.items.every(item => typeof item.text === "string")) {
				state.lists = [...(state.lists ?? []).filter(l => l.heading !== list.heading || l.ordinal !== list.ordinal),list];
			}
		}
		return payload;
	}

	changed(path: string, hash: string): void {
		if (this.snapshot?.path === resolve(path) && this.snapshot.hash !== hash) this.snapshot = undefined;
	}

	/** Actual write inspection must agree with the snapshot offered to the model. */
	guard(name: string, path: string, hash: string): void {
		const offered = this.offered.get(name);
		if (this.staleRequest || (offered && (resolve(path) !== offered.path || hash !== offered.hash))) {
			this.snapshot = undefined;
			this.staleRequest = true;
			throw new Error("The file or its bytes changed after the grounded tool schema was offered. No edit was attempted. Inspect the requested file again with the Incise readers before retrying.");
		}
	}

	private variants(operation: ReturnType<typeof mellumActionTools>[number], base: boolean): { schemas: ObjectSchema[]; grounded: boolean } {
		const initial = structuredClone(operation.schema.parameters) as ObjectSchema;
		if (base) { initial.properties.action = { type: "string", enum: [operation.action] }; initial.required.push("action"); }
		const state = this.snapshot;
		if (!state) return { schemas: [initial], grounded: false };
		if (operation.baseName === "section_edit" && state.sections?.length) {
			initial.properties.section = sectionAddresses(state.sections);
			return { grounded:true,schemas:[initial] };
		}
		if (operation.baseName === "list_edit" && state.lists?.length) {
			return { grounded: true, schemas: state.lists.map(list => {
				const schema = structuredClone(initial); schema.properties.list = addressSchema(list,state.lists!.filter(l => l.heading === list.heading).length > 1);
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
		return changed ? { ...request,tools } : undefined;
	}
}
