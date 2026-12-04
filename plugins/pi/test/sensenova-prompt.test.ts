import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import test from "node:test";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

import inciseExtension from "../extension/index.ts";

const execute = promisify(execFile);
const repository = resolve(process.cwd(), "..", "..");
const standard = ["table_edit", "list_edit", "section_edit", "frontmatter_edit", "table_get", "md_tables", "md_lists", "md_outline"];

for (const scenario of [
	{ profile: "safe-routed", model: "sensenova-loop-9b-q8", framing: "structured" },
	{ profile: "auto", model: "sensenova-loop-9b-q8", framing: "structured" },
	{ profile: "auto", model: "sensenova-loop-9b-q4", framing: "standard" },
	{ profile: "safe-routed", model: "sensenova-loop-9b-q4", framing: "legacy" },
	{ profile: "safe-routed", model: "other-local-model", framing: "legacy" },
	{ profile: "safe-routed", model: "inkling-2-mini-q3", framing: "structured" },
]) {
	test(`${scenario.profile} / ${scenario.model} uses ${scenario.framing} framing`, async (t) => {
		const directory = await mkdtemp(join(tmpdir(), "incise-sensenova-prompt-"));
		t.after(() => rm(directory, { recursive: true, force: true }));
		const path = join(directory, "tables.md");
		await copyFile(join(repository, "corpus/tables/aligned.md"), path);
		const tools = new Map<string, any>();
		const handlers = new Map<string, Array<(...args: any[]) => any>>();
		let active = ["foreign"];
		let staleOutline = false;
		let staleItems = false;
		let staleRows = false;
		const pi = {
			async exec(command: string, args: string[]) {
				const result = await execute(command, args, { encoding: "utf8" });
				if ((staleOutline && args[0] === "outline") || (staleItems && args[0] === "items") || (staleRows && args[0] === "rows")) {
					const payload = JSON.parse(result.stdout);
					payload.hash = "0".repeat(64);
					return { ...result, stdout: JSON.stringify(payload), code: 0, killed: false };
				}
				return { ...result, code: 0, killed: false };
			},
			registerTool(tool: any) { tools.set(tool.name, tool); active.push(tool.name); },
			registerCommand() {},
			on(name: string, handler: (...args: any[]) => any) {
				handlers.set(name, [...(handlers.get(name) ?? []), handler]);
			},
			getActiveTools() { return [...active]; },
			setActiveTools(names: string[]) { active = [...names]; },
		} as unknown as ExtensionAPI;
		const saved = { binary: process.env.INCISE_BIN, profile: process.env.INCISE_PROFILE, family: process.env.INCISE_MODEL_FAMILY };
		process.env.INCISE_BIN = join(repository, "target/debug/incise");
		process.env.INCISE_PROFILE = scenario.profile;
		delete process.env.INCISE_MODEL_FAMILY;
		try {
			await inciseExtension(pi);
		} finally {
			for (const [key, value] of [["INCISE_BIN", saved.binary], ["INCISE_PROFILE", saved.profile], ["INCISE_MODEL_FAMILY", saved.family]]) {
				if (value === undefined) delete process.env[key!];
				else process.env[key!] = value;
			}
		}
		const options = {
			selectedTools: ["foreign", ...standard], hiddenTools: [],
			toolSnippets: { foreign: "Foreign tool" }, toolGuidelines: {}, promptGuidelines: [],
			appendSystemPrompt: "operator appendix", sections: { operator: "keep operator context" },
			cwd: directory, contextFiles: [], skills: [],
		};
		const original = JSON.stringify(options);
		const event = { type: "before_agent_start", prompt: `Tables in \`${path}\`:\n\nRemove the gadget row from the Components table.`,
			systemPrompt: "operator prompt", systemPromptOptions: options };
		const results = [];
		for (const handler of handlers.get("before_agent_start") ?? []) {
			results.push(await handler(event, { cwd: directory, model: { id: scenario.model } }));
		}
		assert.equal(handlers.has("context_with_system"),
			scenario.framing === "structured" && scenario.model === "sensenova-loop-9b-q8");
		if (scenario.framing === "standard") {
			assert.deepEqual(active, ["foreign", ...standard]);
			assert.equal(JSON.stringify(options), original);
		} else {
			assert.deepEqual(active, ["foreign", "table_delete_row_target"]);
			if (scenario.framing === "structured") {
				assert.deepEqual(options.selectedTools, active);
				assert.equal(options.sections.operator, "keep operator context");
				assert.equal(options.appendSystemPrompt, "operator appendix");
			} else {
				assert.equal(JSON.stringify(options), original);
				assert(results.some((result) => result?.systemPrompt?.startsWith("operator prompt\n\n")));
			}
		}
		await copyFile(join(repository, "corpus/tables/ragged.md"), path);
		active = ["foreign", "read", ...standard];
		const nativeReads = scenario.framing === "structured" && scenario.model === "sensenova-loop-9b-q8";
		const whole = { ...event, systemPromptOptions: JSON.parse(original), prompt:
			`Tables in \`${path}\`:\n\nList every component in the Components table with its status and owner.` };
		const readContext = { cwd: directory, model: { id: scenario.model } };
		for (const handler of handlers.get("before_agent_start") ?? []) await handler(whole, readContext);
		assert.deepEqual(active, nativeReads ? ["foreign", "table_query"] : ["foreign", "read", ...standard]);
		if (nativeReads) {
			const before = await readFile(path, "utf8");
			staleRows = true;
			await assert.rejects(() => tools.get("table_query").execute("stale", {}), /document changed after table resolution/);
			staleRows = false;
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(whole, readContext);
			const result = await tools.get("table_query").execute("whole", {});
			assert.equal(result.terminate, true);
			assert.equal(result.details.rows.matched, 3);
			assert.match(result.content[0].text, /widget-core/);
			assert.equal(await readFile(path, "utf8"), before);
			for (const [source, instruction, count] of [
				["corpus/tables/sortable.md", "Which packages in the Packages table are priority high? Give their names and versions.", 2],
				["corpus/tables/multiple-per-section.md", "The Environments heading has three tables: production hosts first, then staging hosts, then scratch hosts. What host is in the staging table, and what region and size is it?", 1],
			] as const) {
				await copyFile(join(repository, source), path);
				const query = { ...whole, systemPromptOptions: JSON.parse(original), prompt: `Tables in \`${path}\`:\n\n${instruction}` };
				for (const handler of handlers.get("before_agent_start") ?? []) await handler(query, readContext);
				assert.deepEqual(active, ["foreign", "table_query"]);
				const answer = await tools.get("table_query").execute("query", {});
				assert.equal(answer.terminate, true);
				assert.equal(answer.details.rows.matched, count);
			}
			await copyFile(join(repository, "corpus/tables/sortable.md"), path);
			const followup = { ...whole, systemPromptOptions: JSON.parse(original), prompt:
				`Tables in \`${path}\`:\n\nWhich packages in the Packages table are priority high? Then explain why they match.` };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(followup, readContext);
			assert(active.includes("read"));
			assert(active.includes("table_query"));
			const continued = await tools.get("table_query").execute("continue", {});
			assert.equal(continued.terminate, undefined);
		}
		await copyFile(join(repository, "corpus/lists/nested-mixed.md"), path);
		active = ["foreign", "read", ...standard];
		const listOptions = JSON.parse(original);
		const listEvent = { ...event, systemPromptOptions: listOptions,
			prompt: `Lists in \`${path}\`:\n\nAdd an item "loose four" at the end of the list under "Loose vs tight" whose items have blank lines between them.` };
		const ctx = { cwd: directory, model: { id: scenario.model } };
		for (const handler of handlers.get("before_agent_start") ?? []) await handler(listEvent, ctx);
		const deferred = scenario.framing === "structured" && scenario.model === "sensenova-loop-9b-q8";
		assert.equal(active.includes("read"), !deferred);
		if (scenario.framing === "standard") assert.deepEqual(active, ["foreign", "read", ...standard]);
		else assert(active.includes("list_append_target"));
		for (const prefix of ["Read the file before editing. ", "If the release is approved, ", "Ask for confirmation first. "]) {
			const guarded = { ...listEvent, systemPromptOptions: JSON.parse(original),
				prompt: listEvent.prompt.replace("Add an item", prefix + "Add an item") };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(guarded, ctx);
			assert.equal(active.includes("read"), !(deferred && prefix.startsWith("Ask")));
			if (deferred && prefix.startsWith("Ask")) {
				assert.deepEqual(active, ["foreign", "approval_request_target"]);
				const before = await readFile(path, "utf8");
				const question = await tools.get("approval_request_target").execute("approval", {});
				assert.equal(question.terminate, true);
				assert.equal(question.details.changed, false);
				assert.match(question.content[0].text, /May I proceed/);
				assert.equal(await readFile(path, "utf8"), before);
				await assert.rejects(() => tools.get("approval_request_target").execute("again", {}), /no longer active/);
				assert.match(guarded.systemPromptOptions.sections.incise_route, /approval before any edit/);
			} else if (deferred && prefix.startsWith("If")) {
				assert.deepEqual(active, ["foreign", "read", "table_get", "md_tables", "md_lists", "md_outline"]);
				assert.match(guarded.systemPromptOptions.sections.incise_route, /condition/);
			} else if (scenario.framing !== "standard") assert(active.includes("list_append_target"));
			assert.equal(guarded.systemPromptOptions.sections.operator, "keep operator context");
		}
		if (deferred) {
			for (const [heading, present] of [["Loose vs tight", true], ["Production approval", false]] as const) {
				for (const suffix of ["", ` in @${path}`]) {
					const conditional = { ...listEvent, systemPromptOptions: JSON.parse(original),
						prompt: listEvent.prompt.replace("Add an item", `If a heading named "${heading}" exists${suffix}, Add an item`) };
					for (const handler of handlers.get("before_agent_start") ?? []) await handler(conditional, ctx);
					assert.equal(active.includes("list_append_target"), present);
					assert.equal(active.includes("section_edit"), false);
					if (!present) {
						assert.deepEqual(active, ["foreign", "condition_result_target"]);
						const before = await readFile(path, "utf8");
						const report = await tools.get("condition_result_target").execute("condition", {});
						assert.equal(report.terminate, true);
						assert.match(report.content[0].text, /no edit was performed/);
						assert.equal(await readFile(path, "utf8"), before);
						await assert.rejects(() => tools.get("condition_result_target").execute("again", {}), /no longer active/);
						assert.match(conditional.systemPromptOptions.sections.incise_route, /does not exist/);
					}
				}
			}
		}
		if (deferred) {
			for (const instruction of [
				'Inspect the loose list under "Loose vs tight" and tell me its current item texts. Do not edit the file.',
				'Do not add, remove or change anything. How many items are in the loose list under "Loose vs tight"?',
				'Ensure the loose list under "Loose vs tight" contains exactly one item "loose three". If it is already present once, leave the file unchanged.',
			]) {
				const inspection = { ...listEvent, systemPromptOptions: JSON.parse(original), prompt: `Tables in \`${path}\`:\n\n${instruction}` };
				for (const handler of handlers.get("before_agent_start") ?? []) await handler(inspection, ctx);
				assert.deepEqual(active, ["foreign", "list_inspection_target"]);
				const before = await readFile(path, "utf8");
				const tool = tools.get("list_inspection_target");
				staleItems = true;
				await assert.rejects(() => tool.execute("stale", {}), /document changed/);
				staleItems = false;
				const result = await tool.execute("inspect", {});
				assert.equal(result.terminate, true);
				assert.match(result.content[0].text, /3 items/);
				assert.match(result.content[0].text, /loose three/);
				assert.equal(await readFile(path, "utf8"), before);
				await assert.rejects(() => tool.execute("again", {}), /no longer active/);
			}
			const explanation = { ...listEvent, systemPromptOptions: JSON.parse(original), prompt:
				`In @${path}: Inspect the loose list under "Loose vs tight" and tell me its current item texts. Do not edit the file. Then explain why the blank lines matter.` };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(explanation, ctx);
			assert(!active.includes("list_inspection_target"));
			assert(active.includes("read"));
			const absent = { ...listEvent, systemPromptOptions: JSON.parse(original), prompt:
				`In @${path}: Ensure the loose list under "Loose vs tight" contains exactly one item "absent". If it is already present once, leave the file unchanged.` };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(absent, ctx);
			assert(!active.includes("list_inspection_target"));
			assert(!active.includes("list_edit"));
		}
		if (deferred) {
			staleOutline = true;
			const raced = { ...listEvent, systemPromptOptions: JSON.parse(original),
				prompt: listEvent.prompt.replace("Add an item", 'If a heading named "Loose vs tight" exists, Add an item') };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(raced, ctx);
			assert.deepEqual(active, ["foreign", "read", "table_get", "md_tables", "md_lists", "md_outline"]);
			staleOutline = false;
		}
		if (deferred) {
			const approved = { ...listEvent, systemPromptOptions: JSON.parse(original) };
			for (const handler of handlers.get("before_agent_start") ?? []) await handler(approved, ctx);
			assert.deepEqual(active, ["foreign", "list_append_target"]);
		}
	});
}
