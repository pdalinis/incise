/** Shared, copy-only Pi wiki host. Candidate differences live in the focus adapter. */
import { resolve } from "node:path";
import { createEditToolDefinition, createReadToolDefinition, createWriteToolDefinition, type ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import focusExtension from "./lfm3_focus_extension.ts";
import { extractMarkdownPath } from "../plugins/pi/extension/minicpm-list.ts";
import { lfm3ReadRequest } from "../plugins/pi/extension/lfm3-read.ts";
import { WikiBoundary, wikiDate } from "./wiki_boundary.ts";
import { createEofReadToolDefinition } from "./wiki_read_status.ts";

export const WIKI_HOST_GUIDANCE = "You are working on a focused local copy of a Markdown wiki. Read INDEX.md first to find the requested information, and read the applicable domain AGENTS.md files before editing. Source instructions below are shared with both evaluated profiles. This host uses Pi tool names: read_file means read, patch means edit (with edits[].oldText/newText), and write_file means write. Any displayed read line numbers are not file content. Incise focus_* tools, when present, are semantic equivalents of the corresponding structured Incise operations. search_files searches only this copied snapshot; files mode uses filename globs (* and ?), content mode uses literal terms with | for alternatives. The date tool runs the local date command; call it for today's date before writing an update stamp. write only creates new Markdown files. Existing structures must use semantic tools; native edit is for authorized prose and update-stamp corrections. Preserve all unrelated bytes and every user constraint. Do not infer missing data or perform unrequested repairs. No shell or network action is available.";

export default async function extension(pi: ExtensionAPI) {
	const cwd = process.env.INCISE_WIKI_CWD, binary = process.env.INCISE_BIN;
	if (!cwd || !binary) throw new Error("Wiki host requires a marked copied cwd and pinned Incise binary.");
	const readStatus = process.env.INCISE_WIKI_READ_STATUS ?? "plain";
	if (readStatus !== "plain" && readStatus !== "eof") throw new Error("Choose plain or eof wiki read status explicitly.");
	const boundary = await WikiBoundary.open(cwd, binary);
	(globalThis as any)[Symbol.for("incise.private-wiki-boundary")] = boundary;
	const rootInstructions = (await boundary.read("AGENTS.md")).toString("utf8");
	const context = `${WIKI_HOST_GUIDANCE}\n\n<copied-wiki-instructions file="AGENTS.md">\n${rootInstructions}\n</copied-wiki-instructions>`;
	const readOperations = { readFile: (path: string) => boundary.read(path), access: async (path: string) => { await boundary.path(path); } };
	pi.registerTool(readStatus === "eof" ? createEofReadToolDefinition(boundary.root, readOperations) : createReadToolDefinition(boundary.root, { operations: readOperations }));
	pi.registerTool(createEditToolDefinition(boundary.root, { operations: { readFile: path => boundary.readForEdit(path), writeFile: (path, content) => boundary.editWrite(path, content), access: async path => { await boundary.path(path); } } }));
	pi.registerTool({ ...createWriteToolDefinition(boundary.root, { operations: { writeFile: (path, content) => boundary.create(path, content), mkdir: path => boundary.directory(path) } }),
		description: "Create a new Markdown file inside this copied wiki. Existing files refuse. Use Incise semantic tools for existing structures, or edit for an authorized prose correction.",
		promptSnippet: "Create new Markdown files in the copied wiki",
		promptGuidelines: ["write is for new files only; use Incise for existing tables, lists, sections and frontmatter."] });
	pi.registerTool({ name: "search_files", label: "search_files", description: "Find files in the copied wiki. target=files takes a filename glob using * or ?; a slash makes it a relative-path glob. target=content searches literal case-insensitive terms, with | between alternatives; optional path restricts content search to one Markdown file. Results are bounded; total_matches and truncated report omitted matches. text_truncated marks a shortened matching line; use read at its line to retrieve the full entry.",
		parameters: { type: "object", properties: { target: { type: "string", enum: ["files", "content"] }, pattern: { type: "string" }, path: { type: "string" }, limit: { type: "integer", minimum: 1, maximum: 50 } }, required: ["target", "pattern"], additionalProperties: false } as any,
		async execute(_id, input: any) { const result = await boundary.search(input); return { content: [{ type: "text", text: JSON.stringify(result) }], details: result }; } });
	pi.registerTool({ name: "date", label: "date", description: "Run the trusted local date command and return today's YYYY-MM-DD date and timezone. No arguments.",
		parameters: { type: "object", properties: {}, additionalProperties: false } as any,
		async execute(_id, input: any) { if (!input || Object.keys(input).length) throw new Error("date takes no arguments."); const today = await wikiDate(); return { content: [{ type: "text", text: today }], details: { date: today } }; } });
	pi.on("before_agent_start", event => ({ systemPrompt: `${event.systemPrompt}\n\n${context}` }));

	const confinedExec = boundary.confineExec(pi.exec.bind(pi));
	const confined = new Proxy(pi, { get(target, property) {
		if (property === "exec") return confinedExec;
		if (property === "registerTool") return (tool: any) => target.registerTool({ ...tool,
			async execute(id: string, input: any, ...rest: any[]) {
				if (input?.path !== undefined) await boundary.path(input.path);
				if (input?.file !== undefined) await boundary.path(input.file);
				return tool.execute(id, input, ...rest);
			} });
		if (property === "on") return (name: string, handler: any) => {
			if (name !== "before_agent_start") return (target.on as any)(name, handler);
			return target.on("before_agent_start", async (event, ctx) => {
				// The frozen package resolves a file before calling exec. Validate
				// both of its path parsers first. Unsafe/missing targets get a
				// routing-only fallback; the model still receives the original user text.
				const paths = [extractMarkdownPath(event.prompt), lfm3ReadRequest(event.prompt)?.path].filter((p): p is string => p !== undefined);
				let safe = true;
				for (const path of new Set(paths)) { try { await boundary.path(resolve(ctx.cwd, path)); } catch { safe = false; } }
				return handler(safe ? event : { ...event, prompt: "" }, ctx);
			});
		};
		const value = Reflect.get(target, property); return typeof value === "function" ? value.bind(target) : value;
	} });
	await focusExtension(confined);
}
