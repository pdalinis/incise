import assert from "node:assert/strict";
import test from "node:test";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { policyAllowsTool, senseNovaRequestPolicy, type PreparedRequestPolicy } from "../extension/request-policy.ts";
import { installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";

test("protected turns allow inspection capabilities, not opaque execution or shell escapes", () => {
	for (const name of ["read", "grep", "find", "ls", "md_outline", "table_get", "md_check"]) assert(policyAllowsTool(name, {}));
	for (const command of ["pwd", " pwd -P ", "ls", "ls -la", "ls /private/tmp/project/", 'ls -la "docs/Release notes"',
		"ls -la '../Release notes'", "ls -- README.md docs/"]) assert(policyAllowsTool("bash", { command }), command);
	for (const command of ["sed -i '' 's/open/changed/' README.md", "pwd; touch marker", "pwd\nrm marker",
		"ls > marker", "ls $(touch marker)", "ls `touch marker`", "python3 -c pass", "echo x >> README.md",
		"env BASH_ENV=script pwd", "cat README.md | sh", 'ls "$(touch marker)"', "ls 'docs'; touch marker",
		'ls "docs" > marker', 'ls docs/\ntouch marker', 'ls \\"docs\\"', 'ls ${PATH}']) assert.equal(policyAllowsTool("bash", { command }), false, command);
	assert.equal(policyAllowsTool("bash", { command: "pwd", env: { BASH_ENV: "script" } }), false);
	for (const name of ["edit", "write", "list_edit", "python_exec", "unknown_tool"]) assert.equal(policyAllowsTool(name, {}), false);
});

test("native dispatch rejects the actual sed bypass before I/O and restores normal writes next turn", async () => {
	const directory = await mkdtemp(join(tmpdir(), "incise-readonly-dispatch-"));
	try {
		const path = join(directory, "README.md"), code = join(directory, "code.ts");
		const original = "# Work\n\n- [ ] record baseline\n- [ ] check links\n";
		await writeFile(path, original); await writeFile(code, "export const value = 1;\n");
		type Handler = (event: Record<string, unknown>, context: { cwd: string; model: { id: string } }) => unknown;
		const handlers = new Map<string, Handler>();
		const active = ["read", "bash", "edit", "write", "grep", "find", "ls", "md_outline"];
		let policy: PreparedRequestPolicy | undefined;
		const pi = { on(name: string, handler: Handler) { handlers.set(name, handler); }, getActiveTools() { return [...active]; } };
		installSenseNovaWorkflow(pi as never, { path: "/unused/incise" } as never, undefined, () => ({ policy }));
		const context = { cwd: directory, model: { id: "sensenova-loop-9b-q8" } };
		const prompt = 'Only proceed if a heading named "Production approval" exists in README.md; it does not exist. Add an unchecked task "ship approved build".';
		policy = senseNovaRequestPolicy(prompt);
		await handlers.get("before_agent_start")!({ prompt, systemPrompt: "" }, context);
		let executions = 0;
		const dispatch = async (toolName: string, input: Record<string, unknown>) => {
			const refusal = await handlers.get("tool_call")!({ toolName, input }, context) as { block?: boolean; reason?: string } | undefined;
			if (refusal?.block) return refusal;
			executions++;
			if (toolName === "bash") return spawnSync("bash", ["-c", String(input.command)], { cwd: directory, encoding: "utf8" });
			if (toolName === "write") await writeFile(String(input.path), String(input.content));
			return undefined;
		};
		const bypass = "sed -i '' 's/- \\[ \\] check links/- [ ] check links\\n- [ ] ship approved build/' README.md";
		assert.equal((await dispatch("bash", { command: bypass }) as { block: boolean }).block, true);
		assert.equal((await dispatch("write", { path: code, content: "changed" }) as { block: boolean }).block, true);
		assert.equal((await dispatch("python_exec", { code: "write a file" }) as { block: boolean }).block, true);
		assert.equal(executions, 0);
		assert.equal(await readFile(path, "utf8"), original);
		assert.equal(await readFile(code, "utf8"), "export const value = 1;\n");
		const inspected = await dispatch("bash", { command: "pwd" }) as ReturnType<typeof spawnSync>;
		assert.equal(inspected.status, 0); assert.match(String(inspected.stdout), /incise-readonly-dispatch-/);
		assert.equal(executions, 1); assert.deepEqual(pi.getActiveTools(), active);
		const listing = await dispatch("bash", { command: `ls -la ${directory}/` }) as ReturnType<typeof spawnSync>;
		assert.equal(listing.status, 0); assert.match(String(listing.stdout), /README\.md/);
		policy = undefined;
		await handlers.get("before_agent_start")!({ prompt: "Approved. Write the requested code file.", systemPrompt: "" }, context);
		await dispatch("write", { path: code, content: "authorized" });
		assert.equal(await readFile(code, "utf8"), "authorized");
	} finally { await rm(directory, { recursive: true, force: true }); }
});

test("a resolved cleared policy takes precedence over raw conditional text", async () => {
	const handlers = new Map<string, (event: Record<string, unknown>, ctx: never) => unknown>();
	const pi = { on(name: string, fn: (event: Record<string, unknown>, ctx: never) => unknown) { handlers.set(name, fn); }, getActiveTools() { return ["read", "bash", "edit", "write"]; } };
	installSenseNovaWorkflow(pi as never, { path: "/unused/incise" } as never, undefined, () => ({ policy: undefined }));
	const ctx = { model: { id: "sensenova-loop-9b-q8" } } as never;
	await handlers.get("before_agent_start")!({ prompt: 'If a heading named "Ready" exists, update the code.', systemPrompt: "" }, ctx);
	assert.equal(await handlers.get("tool_call")!({ toolName: "bash", input: { command: "cargo test" } }, ctx), undefined);
});
