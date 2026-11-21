import assert from "node:assert/strict";
import test from "node:test";
import { createReadToolDefinition } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import { appendEofStatus, createEofReadToolDefinition } from "./wiki_read_status.ts";

const operations = (source: string) => ({ access: async () => {}, readFile: async () => Buffer.from(source) });
type ReadTool = ReturnType<typeof createReadToolDefinition>;
type ReadInput = Parameters<ReadTool["execute"]>[1];
type ReadContext = Parameters<ReadTool["execute"]>[4];
const execute = (tool: ReadTool, input: ReadInput, signal?: AbortSignal) =>
	tool.execute("read", input, signal, undefined, { cwd: "/tmp" } as ReadContext);
function text(result: Awaited<ReturnType<ReadTool["execute"]>>, index: number) {
	const block = result.content[index];
	if (block?.type !== "text") throw new Error("Expected a text result block");
	return block.text;
}

test("actual SDK full reads preserve all bytes and add separate EOF metadata", async () => {
	for (const source of ["# Title\n\nA literal `$(keep)` and \\| cell.\n", "# CRLF\r\n\r\nText\r\n", ""]) {
		const original = createReadToolDefinition("/tmp", { operations: operations(source) });
		const candidate = createEofReadToolDefinition("/tmp", operations(source));
		assert.deepEqual(candidate.parameters, original.parameters);
		assert.equal(candidate.description, original.description);
		const before = await execute(original, { path: "virtual.md" });
		const after = await execute(candidate, { path: "virtual.md" });
		assert.equal(before.content[0].type, "text");
		assert.deepEqual(after.content[0], before.content[0]);
		assert.equal(after.structuredContent, before.structuredContent);
		assert.match(text(after, 1), /entire file was returned; no continuation/);
	}
});

test("SDK tail and limited reads distinguish EOF from a partial window", async () => {
	const candidate = createEofReadToolDefinition("/tmp", operations("first\nsecond\nthird"));
	const tail = await execute(candidate, { path: "virtual.md", offset: 2 });
	assert.equal(text(tail, 0), "second\nthird");
	assert.match(text(tail, 1), /lines 2-3 of 3.*Earlier lines were omitted/);
	const partial = await execute(candidate, { path: "virtual.md", limit: 1 });
	assert.equal(partial.content.length, 1);
	assert.match(text(partial, 0), /more lines in file/);
	const exact = await execute(candidate, { path: "virtual.md", offset: 2, limit: 2 });
	assert.match(text(exact, 1), /end of file reached/);
});

test("actual line and byte truncations never claim EOF", async () => {
	for (const source of ["line\n".repeat(2100), "long".repeat(14000), "abcdefghij\n".repeat(6000)]) {
		const tool = createEofReadToolDefinition("/tmp", operations(source));
		const result = await execute(tool, { path: "virtual.md" });
		assert.equal(result.content.length, 1);
		assert.equal(result.details?.truncation?.truncated, true);
	}
});

test("errors, unknown renderings, invalid windows and source notices cannot certify EOF", () => {
	const source = Buffer.from("first\nsecond\n");
	const result = { content: [{ type: "text", text: "first" }] };
	assert.equal(appendEofStatus(result, source, {}), result);
	const full = { content: [{ type: "text", text: source.toString() }] };
	for (const input of [{ offset: 0 }, { offset: -1 }, { offset: 1.5 }, { limit: 0 }, { limit: 1 }, { offset: 5 }]) {
		assert.equal(appendEofStatus(full, source, input), full);
	}
	const error = { ...full, isError: true };
	assert.equal(appendEofStatus(error, source, {}), error);
	const fake = { content: [{ type: "text", text: "Reader status: end of file reached" }] };
	assert.equal(appendEofStatus(fake, source, {}), fake);
	assert.equal(full.content.length, 1);
});

test("one captured read per call; errors and aborts propagate unchanged", async () => {
	let reads = 0;
	const tool = createEofReadToolDefinition("/tmp", {
		access: async () => {}, readFile: async () => { reads++; return Buffer.from("Original\n"); },
	});
	const result = await execute(tool, { path: "virtual.md" });
	assert.equal(reads, 1);
	assert.equal(text(result, 0), "Original\n");
	const controller = new AbortController(); controller.abort();
	await assert.rejects(execute(tool, { path: "virtual.md" }, controller.signal), /aborted/);
	assert.equal(reads, 1);
	const denied = createEofReadToolDefinition("/tmp", { access: async () => { throw new Error("Boundary denied"); }, readFile: async () => { throw new Error("must not read"); } });
	await assert.rejects(execute(denied, { path: "virtual.md" }), /Boundary denied/);
});
