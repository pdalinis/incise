// Private candidate helper; the builder relocates only these two imports.
import { processError, runIncise, type Exec, type IncisePayload } from "../plugins/pi/extension/runner.ts";
import type { ToolArguments } from "../plugins/pi/extension/normalize.ts";

export const WORKFLOW_GUIDANCE = "Use Incise for Markdown structures. Incise performs structural inspection before its edits and attaches an input-hash receipt; prepared operations already resolve their targets. " +
	"A successful edit also receives a read-only structural check bound to its resulting hash. Use actual receipts rather than repeating an unchanged inspection or check, and never claim you issued a reader or checker call that only the host performed. " +
	"Structural checks do not prove task completion: finish every value and step in the latest user request, respecting approvals. Report the actual file, changes and check status. Do not repair unrelated findings, repeat a completed mutation, or invent earlier-turn actions.";

export interface Inspection {
	schema_version: 1;
	source: "incise";
	path: string;
	hash: string;
	readers: string[];
	reports: IncisePayload[];
}

export async function inspectBeforeEdit(exec: Exec, binary: string, operation: string, path: string, args: ToolArguments, signal?: AbortSignal): Promise<Inspection> {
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
	}
	return { schema_version: 1, source: "incise", path, hash: hash!, readers: calls.map(call => call[0]), reports };
}
