import assert from "node:assert/strict";
import test from "node:test";
import { inciseCliMutations, installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";

test("literal Incise writes are recognized without treating quoted examples or per-call flags as writes", () => {
	for (const command of [
		'cd corpus/tables && incise table-delete-row aligned.md --table "Components" --where "Component=gadget" --if-match abc -q; echo "exit=$?"',
		'"/arbitrary path/工具/incise" table-delete-row "notes α.md" --where "Name=a|b"',
		"env INCISE_PROFILE=auto command incise table-delete-row a.md",
		'"${INCISE_BIN}" table-delete-row a.md',
		"$INCISE_BIN table-delete-row a.md",
		"incise table-delete-row a.md --where '--dry-run'",
		"incise table-delete-row a.md --where='--dry-run'",
		"incise table-delete-row a.md --dry-run; incise table-delete-row a.md",
		"incise table-delete-row a.md; incise table-delete-row --help",
	]) assert.deepEqual(inciseCliMutations(command), ["table-delete-row"], command);
	for (const command of [
		"which incise; incise --help", "incise tables a.md && incise rows a.md --table Components",
		"incise table-delete-row --help", "incise table-delete-row a.md --dry-run",
		'echo "incise table-delete-row a.md"', "printf '%s' 'incise table-delete-row a.md'",
		"# incise table-delete-row a.md\npwd", "echo incise table-delete-row a.md",
		"not-incise table-delete-row a.md", "incise check a.md --json",
		"cat <<'EXAMPLE'\nincise table-delete-row a.md\nEXAMPLE",
		"incise frontmatter-set a.md --overwrite --dry-run",
	]) assert.deepEqual(inciseCliMutations(command), [], command);
	assert.deepEqual(inciseCliMutations("incise table-delete-row a.md --where 'Name=a;b'; incise frontmatter-set a.md --key v --value 2"), ["table-delete-row", "frontmatter-set"]);
});

function harness(tools: string[], prepared?: string) {
	const handlers = new Map<string, (...args: any[]) => any>();
	const pi = { on(name: string, handler: (...args: any[]) => any) { handlers.set(name, handler); }, getActiveTools() { return tools; } };
	installSenseNovaWorkflow(pi as never, { path: "/unused/incise" } as never, () => prepared);
	const ctx = { cwd: "/tmp", model: { id: "sensenova-loop-9b-q8" } };
	return {
		async start(prompt: string) { await handlers.get("before_agent_start")!({ prompt, systemPrompt: "Original" }, ctx); },
		async call(command: string, model = ctx.model) { return handlers.get("tool_call")!({ toolName: "bash", input: { command } }, { ...ctx, model }); },
	};
}

test("actual hook applies the existing prepared binding remedy to CLI writes only", async () => {
	const h = harness(["bash", "read", "table_delete_row_target"], "Use table_delete_row_target with its advertised arguments.");
	await h.start("Remove gadget from Components.");
	assert.deepEqual(await h.call('cd corpus/tables && incise table-delete-row aligned.md --table "Components" --where "Component=gadget" --if-match abc -q; echo "exit=$?"'), {
		block: true, reason: "Use table_delete_row_target with its advertised arguments.",
	});
	assert.equal(await h.call("incise table-delete-row a.md --dry-run"), undefined);
	assert.equal(await h.call("incise table-delete-row --help"), undefined);
	assert.equal(await h.call("incise tables a.md"), undefined);
	assert.equal(await h.call("incise table-delete-row a.md", { id: "other-model" }), undefined);
});

test("native fallback preserves unpublished operations, unavailable bindings, and original request policies", async () => {
	const h = harness(["bash", "read", "table_edit", "list_edit", "section_edit", "frontmatter_edit"]);
	await h.start("Make the requested changes.");
	for (const [action, name] of [["table-delete-row", "table_edit"], ["list-add-item", "list_edit"], ["section-append", "section_edit"], ["frontmatter-set", "frontmatter_edit"]]) {
		const result = await h.call(`incise ${action} a.md`);
		assert.equal(result.block, true); assert.ok(result.reason.includes(name));
	}
	assert.equal(await h.call("incise table-delete a.md --confirm"), undefined);
	assert.equal(await harness(["bash", "read"]).call("incise table-delete-row a.md"), undefined);
	await h.start("Inspect the table. Do not edit any files.");
	assert.match((await h.call("incise table-delete-row a.md")).reason, /Only read-only inspection/);
	await h.start("Ask me for approval before changing anything.");
	assert.equal((await h.call("incise table-delete-row a.md")).block, true);
	const done = harness(["bash", "table_delete_row_target"], "The edit already completed; no further Markdown mutation.");
	assert.match((await done.call("incise table-delete-row a.md")).reason, /already completed/);
});
