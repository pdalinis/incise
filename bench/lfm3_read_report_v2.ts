/** Benchmark-only candidate: complete request parsing and guarded exact reports. */
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import nativeGate from "./lfm3_native_gate_full.ts";
import { parseTableSummary } from "../plugins/pi/extension/safe-routed.ts";
import { runIncise, processError } from "../plugins/pi/extension/runner.ts";

import { resolveQuery } from './lfm3_strict_query.ts';
export { resolveQuery };

export const READ_SUFFIX = "Make only the requested change. Preserve all other file content and formatting.\nThis is a read-only question. Use report_table to submit the full heading path (ancestors separated by ' > '), all source column names, complete matching rows in source order, matched count, and total source data-row count. Preserve raw cell text including backslashes. Do not change the file.";

export function readRequest(prompt: string): { path: string; instruction: string } | undefined {
	const match = prompt.match(/^File: `([^`\r\n]+\.md)`\r?\n\r?\n([^\r\n]+)\r?\n\r?\n([\s\S]+)$/);
	if (!match || match[3] !== READ_SUFFIX || /\b(?:unless|except|instead|if|when|provided|do not|don't)\b/i.test(match[2])) return undefined;
	return { path: match[1], instruction: match[2] };
}

export function exactReport(value: any) {
	if (!value || typeof value.heading !== "string" || !Array.isArray(value.columns) || !value.columns.every((v: unknown) => typeof v === "string") ||
		!Array.isArray(value.rows) || !value.rows.every((r: unknown) => Array.isArray(r) && r.length === value.columns.length && r.every(v => typeof v === "string")) ||
		!Number.isInteger(value.matched) || !Number.isInteger(value.total) || value.matched !== value.rows.length || value.total < value.matched) {
		throw new Error("Invalid structured table result; report refused.");
	}
	return structuredClone({ heading: value.heading, columns: value.columns, rows: value.rows, matched: value.matched, total: value.total });
}

export default async function extension(pi: ExtensionAPI) {
	await nativeGate(pi);
	if (process.env.INCISE_LFM3_HOST_REPORT !== "1") return;
	pi.on("before_agent_start", async (event, ctx) => {
		const request = readRequest(event.prompt);
		if (!request) return;
		const path = resolve(ctx.cwd, request.path);
		if (path !== resolve(process.env.INCISE_LFM3_CWD!, process.env.INCISE_LFM3_FIXTURE!)) throw new Error("Report target escaped the fixture.");
		const binary = process.env.INCISE_BIN!;
		const inspected = await runIncise(pi.exec.bind(pi), binary, ["tables", path]);
		if (inspected.code || inspected.payload.ok === false) throw processError(inspected);
		const query = resolveQuery(parseTableSummary(String(inspected.payload.text ?? "")), request.instruction);
		if (!query) return;
		const before = await readFile(path);
		let completed = false;
		let inFlight = false;
		pi.registerTool({
			name: "report_table", label: "Report resolved table query",
			description: `Execute and report the host-resolved table query ${JSON.stringify(query)}. The host builds every cell, count and column directly from Incise output. Call with {} once; do not supply report fields.`,
			parameters: { type: "object", properties: {}, additionalProperties: false } as any,
			async execute() {
				if (completed || inFlight) throw new Error("The resolved table report is already running or succeeded.");
				inFlight = true;
				try {
				if (!(await readFile(path)).equals(before)) throw new Error("Source changed after query resolution.");
				const result = await runIncise(pi.exec.bind(pi), binary, ["rows", path, "--args", JSON.stringify(query)]);
				if (result.code || result.payload.ok === false) throw processError(result);
				const report = exactReport(result.payload.rows);
				if (!(await readFile(path)).equals(before)) throw new Error("Read-only query changed the source.");
				completed = true;
				pi.setActiveTools(["read"]);
				return { content: [{ type: "text", text: JSON.stringify(report) }], details: { report, query, hostComputed: true, sourceHash: result.payload.hash } };
				} finally { inFlight = false; }
			},
		});
		pi.setActiveTools(["read", "report_table"]);
		return { systemPrompt: `${event.systemPrompt}\n\nIncise resolved this read-only table query. Call report_table once with {}; the tool submits the exact rows and counts. You do not need to copy or calculate report fields.` };
	});
}
