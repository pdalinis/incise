import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import type { ResolvedBinary } from "./binary.ts";
import { resolveLfm3Query } from "./lfm3-query.ts";
import { parseTableSummary, type RouteSpec } from "./safe-routed.ts";
import { runIncise } from "./runner.ts";

const PRESERVE = "Make only the requested change. Preserve all other file content and formatting.";
const READ_FOOTER = "This is a read-only question. Use report_table to submit the full heading path (ancestors separated by ' > '), all source column names, complete matching rows in source order, matched count, and total source data-row count. Preserve raw cell text including backslashes. Do not change the file.";

export const QUERY_COMPLETION_GUIDANCE = "Query complete. The JSON above contains every matching row for the host-resolved query in the tool description, in source order. matched counts these returned rows; total counts all source data rows before filtering. Zero or multiple matches are valid complete results. Answer the user's question from these rows now: if matched is zero, say there are no matches; otherwise include all matches. Preserve raw cell text and counts. No further file read or query is needed for this request.";

export function lfm3ReadRequest(prompt: string): { path: string; instruction: string } | undefined {
	const framed = prompt.match(/^File: `([^`\r\n]+\.md)`\r?\n\r?\n([^\r\n]+)\r?\n\r?\n([\s\S]+)$/);
	if (framed) {
		if (framed[3] !== PRESERVE && framed[3] !== `${PRESERVE}\n${READ_FOOTER}`) return undefined;
		return { path: framed[1], instruction: framed[2] };
	}
	const plain = prompt.match(/^In\s+`([^`\r\n]+\.md)`,\s*([^\r\n]+)$/i);
	return plain ? { path: plain[1], instruction: plain[2] } : undefined;
}

export interface ExactTableReport {
	heading: string;
	columns: string[];
	rows: string[][];
	matched: number;
	total: number;
}

export function exactTableReport(value: unknown): ExactTableReport {
	const v = value as Partial<ExactTableReport> | null;
	if (!v || typeof v.heading !== "string" || !Array.isArray(v.columns) || !v.columns.every(c => typeof c === "string") ||
		!Array.isArray(v.rows) || !v.rows.every(r => Array.isArray(r) && r.length === v.columns!.length && r.every(c => typeof c === "string")) ||
		!Number.isInteger(v.matched) || !Number.isInteger(v.total) || v.matched !== v.rows.length || v.total! < v.matched!) {
		throw new Error("Invalid structured table result; report refused.");
	}
	return structuredClone({ heading: v.heading, columns: v.columns, rows: v.rows, matched: v.matched, total: v.total }) as ExactTableReport;
}

export async function lfm3ReadRoute(
	pi: ExtensionAPI, binary: ResolvedBinary, prompt: string, cwd: string,
): Promise<RouteSpec | null | undefined> {
	const request = lfm3ReadRequest(prompt);
	if (!request || !/^(?:List every |Which |In the .+ table,|The Environments )/i.test(request.instruction)) return undefined;
	const path = resolve(cwd, request.path);
	let source: Buffer;
	try { source = await readFile(path); } catch { return null; }
	const inspected = await runIncise(pi.exec.bind(pi), binary.path, ["tables", path]);
	if (inspected.code || inspected.payload.ok === false || typeof inspected.payload.hash !== "string") return null;
	if (!(await readFile(path)).equals(source)) return null;
	const query = resolveLfm3Query(parseTableSummary(String(inspected.payload.text ?? "")), request.instruction);
	if (!query) return null;
	return {
		kind: "table-query", path, source,
		schema: {
			name: "table_query",
			description: `Execute the host-resolved table query ${JSON.stringify(query)}. The host returns exact source cells, columns and counts as JSON. Call with {} once; do not supply query or report fields.`,
			parameters: { type: "object", properties: {}, additionalProperties: false },
		},
		operation: "rows", write: false, arguments: () => query,
		formatResult(result) {
			if (result.payload.hash !== inspected.payload.hash) throw new Error("Source changed after query resolution.");
			const report = exactTableReport(result.payload.rows);
			return { text: `${JSON.stringify(report)}\n\n${QUERY_COMPLETION_GUIDANCE}`, details: { report, query, hostComputed: true, sourceHash: result.payload.hash } };
		},
		systemPrompt: "Incise resolved this read-only table query. Call table_query once with {}; the tool returns exact rows and counts. Answer from that result without changing cell text or recalculating counts.",
	};
}
