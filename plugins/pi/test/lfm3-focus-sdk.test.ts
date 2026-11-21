import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, readFile, realpath, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager } from "@earendil-works/pi-coding-agent";

test("real SDK carries dynamic target choices, receipts and guarded retries without inference", { timeout: 30_000 }, async () => {
	const root = resolve(process.cwd(), "../..");
	const temp = await realpath(await mkdtemp(join(tmpdir(), "incise-focus-sdk-")));
	const cwd = join(temp, "wiki"), agentDir = join(temp, "agent");
	await mkdir(cwd); await mkdir(agentDir);
	await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/cedar-operations.md"), join(cwd, "handbook.md"));
	const before = await readFile(join(cwd, "handbook.md"), "utf8");
	const saved = { INCISE_BIN: process.env.INCISE_BIN, INCISE_PROFILE: process.env.INCISE_PROFILE, INCISE_LFM3_FOCUS: process.env.INCISE_LFM3_FOCUS, INCISE_LFM3_NAVIGATION: process.env.INCISE_LFM3_NAVIGATION };
	process.env.INCISE_BIN = join(root, "target/debug/incise");
	process.env.INCISE_PROFILE = "lfm3-routed"; process.env.INCISE_LFM3_FOCUS = "1"; process.env.INCISE_LFM3_NAVIGATION = "default";
	const originalFetch = globalThis.fetch;
	const requests: any[] = [];
	let candidate: string;
	let session: Awaited<ReturnType<typeof createAgentSession>>["session"] | undefined;
	globalThis.fetch = async (input, init) => {
		assert.equal(String(input), "http://127.0.0.1:1/v1/chat/completions");
		const payload = JSON.parse(String(init?.body)); requests.push(payload);
		const number = requests.length;
		assert(number <= 6, "Scripted SDK sequence exhausted; no inference fallback.");
		let call: { name: string; arguments: Record<string, unknown> } | undefined;
		const names = payload.tools.map((t: any) => t.function.name);
		if (number === 1) {
			assert(names.includes("md_focus")); assert(!names.includes("focus_select"));
			call = { name: "md_focus", arguments: { path: "handbook.md", kind: "list" } };
		} else if (number === 2) {
			assert(names.includes("focus_select")); assert(!names.includes("md_focus")); assert(!names.includes("focus_list_check"));
			const schema = payload.tools.find((t: any) => t.function.name === "focus_select").function.parameters;
			assert.deepEqual(schema.required, ["candidate"]); assert.equal(schema.properties.candidate.enum.length, 2);
			candidate = schema.properties.candidate.enum[1];
			assert.match(payload.messages.at(-1).content, /task checkboxes/);
			call = { name: "focus_select", arguments: {} };
		} else if (number === 3) {
			assert(names.includes("focus_select")); assert(!names.includes("focus_list_check"));
			assert.match(payload.messages.at(-1).content, /candidate/);
			call = { name: "focus_select", arguments: { candidate } };
		} else if (number === 4) {
			assert(names.includes("focus_list_check")); assert(!names.includes("focus_select"));
			assert.match(payload.messages.at(-1).content, /Selected list.*focus_list_check/);
			call = { name: "focus_list_append", arguments: { text: "- [ ] Must not be appended" } };
		} else if (number === 5) {
			assert.match(payload.messages.at(-1).content, /content only.*No edit/);
			assert.equal(await readFile(join(cwd, "handbook.md"), "utf8"), before);
			call = { name: "focus_list_check", arguments: { match: "notify on-call", checked: true } };
		} else {
			assert(!names.includes("focus_list_check")); assert(names.includes("md_focus"));
			assert.match(payload.messages.at(-1).content, /Applied:/);
		}
		const delta = call ? { tool_calls: [{ index: 0, id: `scripted-${number}`, type: "function", function: { name: call.name, arguments: JSON.stringify(call.arguments) } }] } : { content: "Done." };
		const chunks = [{ choices: [{ index: 0, delta: { role: "assistant", ...delta }, finish_reason: null }] }, { choices: [{ index: 0, delta: {}, finish_reason: call ? "tool_calls" : "stop" }], usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } }];
		return new Response(chunks.map(c => `data: ${JSON.stringify({ id: `cpu-${number}`, object: "chat.completion.chunk", ...c })}\n\n`).join("") + "data: [DONE]\n\n", { headers: { "Content-Type": "text/event-stream" } });
	};
	try {
		const resourceLoader = new DefaultResourceLoader({ cwd, agentDir, additionalExtensionPaths: [join(root, "plugins/pi/extension/index.ts")], noExtensions: true, noSkills: true, noPromptTemplates: true, noThemes: true, noContextFiles: true });
		await resourceLoader.reload();
		const modelRuntime = await ModelRuntime.create({ authPath: join(agentDir, "auth.json"), modelsPath: join(agentDir, "models.json") });
		modelRuntime.registerProvider("focus-scripted", { baseUrl: "http://127.0.0.1:1/v1", api: "openai-completions", apiKey: "cpu-only", models: [{ id: "lfm3-scripted", name: "LFM3 CPU fixture", reasoning: false, input: ["text"], cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, contextWindow: 32768, maxTokens: 8192 }] });
		await modelRuntime.refresh({ allowNetwork: false });
		const model = modelRuntime.getModel("focus-scripted", "lfm3-scripted"); assert(model);
		({ session } = await createAgentSession({ cwd, agentDir, modelRuntime, model, resourceLoader, thinkingLevel: "off", tools: ["read", "md_focus", "focus_select", "incise_standard", "focus_list_check", "focus_list_append", "list_edit", "md_lists"], sessionManager: SessionManager.inMemory(cwd), settingsManager: SettingsManager.inMemory({ compaction: { enabled: false }, retry: { enabled: false } }) }));
		await session.prompt("Check off the on-call notification in the handbook.");
		assert.equal(requests.length, 6);
		assert.equal(await readFile(join(cwd, "handbook.md"), "utf8"), before.replace("- [ ] notify on-call", "- [x] notify on-call"));
	} finally {
		session?.dispose(); globalThis.fetch = originalFetch;
		for (const [key, value] of Object.entries(saved)) { if (value === undefined) delete process.env[key]; else process.env[key] = value; }
		await rm(temp, { recursive: true, force: true });
	}
});
