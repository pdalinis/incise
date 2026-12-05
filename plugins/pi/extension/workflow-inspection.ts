// Structural inspection and hash-bound workflow guidance.
import { processError, runIncise, type Exec, type IncisePayload } from "./runner.ts";
import type { ToolArguments } from "./normalize.ts";

export const WORKFLOW_GUIDANCE = "Use Incise for Markdown structures. Incise performs structural inspection before its edits and attaches an input-hash receipt; prepared operations already resolve their targets. An advertised prepared tool is an Incise structured binding for this request. Use it with its advertised arguments instead of reconstructing CLI commands; the host already resolved the target, including any required ordinal. " +
	"A successful edit also receives a read-only structural check bound to its resulting hash. Use actual receipts rather than repeating an unchanged inspection or check, and never claim you issued a reader or checker call that only the host performed. " +
	"Structural checks do not prove task completion: finish every value and step in the latest user request, respecting approvals. Report the actual file, changes and check status. When reporting a check, use its literal status: clean requires status clean and zero findings; info, warning and error are not clean. For list add-item, text is only the item content: omit bullet, number and checkbox markers. Incise supplies the target list formatting and task checkbox. Preserve the content inside user quotation marks exactly, including capitalization; quotation marks delimit that content unless the user explicitly requests them as content. An explicit request to add frontmatter keys authorizes creating a missing YAML frontmatter block above the existing document. Preserving the body means keeping its existing heading and body bytes unchanged; requested metadata need not match text in that body. Still respect explicit approval requirements and other prerequisites. For frontmatter_edit, pass the requested JSON value directly. For example, the string alpha is value=\"alpha\", not a string containing additional quote characters; Incise supplies YAML quoting. Pass integers, booleans and null as JSON values of those types. Compare actual values with the request; a clean structural check alone does not prove their correctness. Do not repair unrelated findings, repeat a completed mutation, or invent earlier-turn actions.";

export interface Inspection {
	schema_version: 1;
	source: "incise";
	path: string;
	hash: string;
	readers: string[];
	reports: IncisePayload[];
}

export async function inspectBeforeEdit(exec: Exec, binary: string, operation: string, path: string, args: ToolArguments, signal?: AbortSignal,
	observe?: (reader: string, payload: IncisePayload) => Promise<unknown>): Promise<Inspection> {
	const family = operation.split("-")[0];
	const reader = ({ table: "tables", list: "lists", section: "outline", frontmatter: "keys" } as Record<string, string>)[family];
	if (!reader) throw new Error("No structural inspection is defined for this operation.");
	const calls = [[reader, path]];
	if (family === "table") {
		const target: ToolArguments = { table: args.table };
		if (args.where !== undefined) target.where = args.where;
		calls.push(["rows", path, "--args", JSON.stringify(target)]);
	}
	const reports: IncisePayload[] = [];
	let hash: string | undefined;
	for (const call of calls) {
		const result = await runIncise(exec, binary, call, signal);
		if (result.code !== 0 || result.payload.ok === false) throw processError(result);
		if (typeof result.payload.hash !== "string" || !/^[0-9a-f]{64}$/.test(result.payload.hash)) throw new Error("The structural inspection did not return a valid document hash; no edit was attempted.");
		if (hash && hash !== result.payload.hash) throw new Error("The document changed during structural inspection; inspect it again before editing.");
		hash = result.payload.hash;
		reports.push(result.payload);
		await observe?.(call[0],result.payload);
	}
	return { schema_version: 1, source: "incise", path, hash: hash!, readers: calls.map(call => call[0]), reports };
}
