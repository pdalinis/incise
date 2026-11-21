/** Evaluation-only EOF metadata. Not loaded by either measured host or package. */
import { createReadToolDefinition, type ReadOperations } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";

type Input = { offset?: number; limit?: number };
type Result = { content: Array<{ type: string; text?: string }>; isError?: boolean };

export function appendEofStatus<T extends Result>(result: T, source: Buffer, input: Input): T {
	if (result.isError || result.content.length !== 1 || result.content[0].type !== "text") return result;
	for (const value of [input.offset, input.limit]) {
		if (value !== undefined && (!Number.isSafeInteger(value) || value < 1)) return result;
	}
	// Match the SDK's line-address convention, including its final empty line.
	const lines = source.toString("utf8").split("\n");
	const start = (input.offset ?? 1) - 1;
	if (start >= lines.length || (input.limit !== undefined && input.limit < lines.length - start)) return result;
	// Certify the actual returned bytes, rather than inferring EOF from a missing
	// truncation flag or trusting a notice embedded in the source document.
	if (result.content[0].text !== lines.slice(start).join("\n")) return result;
	const note = `Reader status (not file content): end of file reached; returned lines ${start + 1}-${lines.length} of ${lines.length}. ${start === 0 ? "The entire file was returned; no continuation is needed." : "Earlier lines were omitted."}`;
	return { ...result, content: [...result.content, { type: "text", text: note }] };
}

/** Capture the same read buffer used by the SDK; never reread a moving file. */
export function createEofReadToolDefinition(cwd: string, operations: ReadOperations) {
	const original = createReadToolDefinition(cwd, { operations });
	return { ...original, execute: async (...args: Parameters<typeof original.execute>) => {
		let captured: Buffer | undefined;
		const tool = createReadToolDefinition(cwd, { operations: { ...operations,
			readFile: async path => { const buffer = await operations.readFile(path); captured = buffer; return buffer; },
		} });
		const result = await tool.execute(...args);
		return captured ? appendEofStatus(result, captured, args[1]) : result;
	} };
}
