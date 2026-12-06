import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import test from "node:test";
import { SessionManager, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { approvedSectionAppendPrompt, miniCpm5ApprovedAppendPrompt } from "../extension/approved-followup.ts";
import { installSafeRoutedProfile } from "../extension/safe-routed.ts";
import { approvedAppendPayload, installSenseNovaWorkflow } from "../extension/sensenova-workflow.ts";
import { senseNovaRequestPolicy } from "../extension/request-policy.ts";

const request = 'I want to append "Keep: literal **content**." to Notes in guide.md. Ask me for approval before changing anything.';
const approval = "Approved. Add that sentence now and tell me which file you changed.";
const question = "No Incise edit was performed. May I proceed with your requested edit?";
function messages(prompt = request): any[] {
	return [
		{ role: "user", content: [{ type: "text", text: prompt }], timestamp: 1 },
		{ role: "assistant", content: [{ type: "toolCall", id: "approval-1", name: "approval_request_target", arguments: {} }], timestamp: 2 },
		{ role: "toolResult", toolCallId: "approval-1", toolName: "approval_request_target", isError: false,
			content: [{ type: "text", text: question }], details: { route: "approval-request", validated: true, changed: false }, timestamp: 3 },
	];
}
const entries = (values = messages()) => values.map(message => ({ type: "message", message }));

test("MiniCPM file-prefixed approvals preserve the native proof and file scope", () => {
	const original = 'In `logs/review.md`: Ask me for approval before appending "Reviewed." to Notes.';
	const branch = entries(messages(original)), snapshot = structuredClone(branch);
	const answer = 'In `logs/review.md`: Yes, proceed with that exact pending append.';
	assert.equal(miniCpm5ApprovedAppendPrompt(answer, branch), 'In logs/review.md, add the sentence "Reviewed." to the "Notes" section.');
	assert.deepEqual(branch, snapshot);
	assert.equal(miniCpm5ApprovedAppendPrompt(answer.replace('logs/review.md', 'other.md'), branch), undefined);
	assert.equal(miniCpm5ApprovedAppendPrompt(answer.replace('Yes, proceed', 'Do not proceed'), branch), undefined);
	const failed = structuredClone(branch); failed[2].message.isError = true;
	assert.equal(miniCpm5ApprovedAppendPrompt(answer, failed), undefined);
	assert.equal(miniCpm5ApprovedAppendPrompt(answer, branch.slice(0, 2)), undefined);
	assert.equal(miniCpm5ApprovedAppendPrompt(answer, entries(messages(original + ' Preview first.'))), undefined);
});

test("approved append choice preserves complete payloads and explicit caller choices", () => {
	const payload = { model: "local", messages: [{ role: "user", content: approval }],
		tools: [{ type: "function", function: { name: "section_append_target", parameters: { type: "object", properties: {}, additionalProperties: false } } }],
		temperature: 1, max_tokens: 4096, parallel_tool_calls: false };
	const selected = approvedAppendPayload("section_append_target", payload);
	assert.deepEqual(selected, { ...payload, tool_choice: { type: "function", function: { name: "section_append_target" } } });
	assert.equal(selected?.messages, payload.messages); assert.equal(selected?.tools, payload.tools);
	assert.equal(Object.hasOwn(payload, "tool_choice"), false);
	for (const choice of ["none", "required", { type: "function", function: { name: "read" } }]) {
		assert.equal(approvedAppendPayload("section_append_target", { ...payload, tool_choice: choice }), undefined);
	}
	for (const value of [null, [], {}, { ...payload, tools: [] }, { ...payload, messages: undefined },
		{ ...payload, tools: [{ type: "function", function: { name: "section_append_target", parameters: { type: "object", properties: { text: {} }, additionalProperties: false } } }] }]) {
		assert.equal(approvedAppendPayload("section_append_target", value), undefined);
	}
	assert.equal(approvedAppendPayload(undefined, payload), undefined);
	assert.equal(approvedAppendPayload("section_edit", payload), undefined);
});

test("recover a literal pending append only from its paired native question", () => {
	for (const prompt of [approval, "Approved.", "Yes", "Yes, proceed.", "Yes. Make that edit."]) {
		assert.equal(approvedSectionAppendPrompt(prompt, entries()), 'In guide.md, add the sentence "Keep: literal **content**." to the "Notes" section.');
	}
	for (const prompt of ["No", "Maybe", "ok", "Yes, but preview first.", "Approved. Use other.md instead.", "Approved. Add it twice.", 'Add "Approved." to Notes.']) {
		assert.equal(approvedSectionAppendPrompt(prompt, entries()), undefined);
	}
	for (const original of [request + " Preserve only this paragraph.", request.replace("append", "delete"),
		request.replace(" in guide.md", " in guide.md and other.md"), request.replace("Keep:", " Keep:"),
		request.replace("Ask me", "Preview first. Ask me")]) {
		assert.equal(approvedSectionAppendPrompt(approval, entries(messages(original))), undefined);
	}
});

test("missing, failed, altered, or unpaired receipts never recover edit arguments", () => {
	const mutations = [
		(m: any[]) => { m[2].isError = true; },
		(m: any[]) => { delete m[2].details; },
		(m: any[]) => { m[2].details.validated = false; },
		(m: any[]) => { m[2].details.changed = true; },
		(m: any[]) => { m[2].toolCallId = "different"; },
		(m: any[]) => { m[2].content[0].text = "May I proceed?"; },
		(m: any[]) => { m[1].content[0].arguments = { path: "other.md" }; },
		(m: any[]) => { m[1].content.push({ type: "toolCall", name: "edit" }); },
		(m: any[]) => { m[1].content.unshift({ type: "image", data: "unread" }); },
		(m: any[]) => { m[1].content.unshift({ type: "text", text: null }); },
		(m: any[]) => { m[0].content.push({ type: "image", data: "unread" }); },
		(m: any[]) => { m.push({ role: "user", content: [{ type: "text", text: "Cancel." }] }); },
		(m: any[]) => { m.push({ role: "assistant", content: [{ type: "text", text: "A later question?" }] }); },
	];
	for (const mutate of mutations) {
		const values = messages(); mutate(values);
		assert.equal(approvedSectionAppendPrompt(approval, entries(values)), undefined);
	}
	for (const marker of ["compaction", "branch_summary", "custom_message", "context_edit"]) {
		assert.equal(approvedSectionAppendPrompt(approval, [...entries(), { type: marker }]), undefined);
	}
	assert.equal(approvedSectionAppendPrompt(approval, []), undefined);
	assert.equal(approvedSectionAppendPrompt(approval, entries().slice(1)), undefined);
});

test("approval text prefaces cannot supply or replace the user's literal edit arguments", () => {
	for (const text of ["I'll start by reading the target file.", "Instead, delete other.md.", "The approved text is something else."]) {
		const values = messages(); values[1].content.unshift({ type: "text", text });
		assert.equal(approvedSectionAppendPrompt(approval, entries(values)),
			'In guide.md, add the sentence "Keep: literal **content**." to the "Notes" section.');
		assert.equal(values[1].content[0].text, text);
	}
});

test("the recorded failed Pi approval is recoverable without using its invented continuation", async () => {
	const root = resolve(process.cwd(), "..", "..");
	const rows = (await readFile(join(root, "bench/results/sensenova_pi_candidate010_patched_runtime_focus8_v2_20261202_live/raw.jsonl"), "utf8")).trim().split("\n").map(line => JSON.parse(line));
	const branch = rows[0].events.filter((event: any) => event.type === "message_end").map((event: any) => ({ type: "message", message: event.message }));
	assert.equal(approvedSectionAppendPrompt(rows[1].prompt, branch),
		'In docs/HERMES.md, add the sentence "Fixture note: approvals stay explicit." to the "Troubleshooting" section.');
});

test("disk-backed approval resume prepares one guarded append with a real final-hash check", async t => {
	const directory = await mkdtemp(join(tmpdir(), "incise-approved-followup-"));
	t.after(() => rm(directory, { recursive: true, force: true }));
	const path = join(directory, "guide.md");
	const before = "# Guide\n\n## Notes\n\nExisting text.\n\n## Other\n\nKeep this.\n";
	await writeFile(path, before);
	const binary = { path: resolve(process.cwd(), "../../target/debug/incise"), source: "environment" as const };
	const execute = promisify(execFile);
	const standard = ["section_edit", "table_edit", "list_edit", "frontmatter_edit", "md_outline", "md_tables", "md_lists", "table_get"];
	function harness(session: SessionManager, model = "sensenova-loop-9b-q8") {
		const tools = new Map<string, any>(), hooks = new Map<string, any[]>();
		let active = ["read", "bash", "edit", "write", ...standard];
		const pi = {
			async exec(command: string, args: string[]) {
				try { const value = await execute(command, args, { encoding: "utf8" }); return { ...value, code: 0, killed: false }; }
				catch (error: any) { return { stdout: error.stdout, stderr: error.stderr, code: error.code, killed: false }; }
			},
			on(name: string, handler: any) { hooks.set(name, [...(hooks.get(name) ?? []), handler]); },
			registerTool(tool: any) { tools.set(tool.name, tool); },
			getActiveTools() { return [...active]; }, setActiveTools(names: string[]) { active = [...names]; },
		} as unknown as ExtensionAPI;
		let routing: ReturnType<typeof installSafeRoutedProfile>;
		installSenseNovaWorkflow(pi, binary, name => routing.markdownMutationRemedy(name), () => routing.requestPolicyState(), undefined,
			() => routing.approvedFollowupBinding());
		routing = installSafeRoutedProfile(pi, binary, { standardTools: standard, isEnabled: () => true,
			requestPolicy: (_ctx, prompt) => senseNovaRequestPolicy(prompt), nativeCompletion: (_ctx, kind) => kind === "approval-request" });
		const ctx = { cwd: directory, model: { id: model }, sessionManager: session };
		return { tools, ctx, active: () => active, async emit(name: string, event: any) {
			let reply: any;
			for (const hook of hooks.get(name) ?? []) reply = await hook(event, ctx) ?? reply;
			return reply;
		} };
	}
	const session = SessionManager.create(directory, join(directory, "sessions"));
	const first = harness(session);
	await first.emit("before_agent_start", { prompt: request, systemPrompt: "Operator" });
	assert(first.active().includes("approval_request_target"));
	assert(!first.active().includes("section_append_target"));
	const values = messages();
	values[1].content.unshift({ type: "text", text: "I'll start by reading the target file." });
	session.appendMessage(values[0]); session.appendMessage(values[1]);
	const questionResult = await first.tools.get("approval_request_target").execute("approval-1", {}, undefined, undefined, first.ctx);
	assert.equal(questionResult.terminate, true);
	session.appendMessage({ ...values[2], content: questionResult.content, details: questionResult.details });
	assert.equal(await readFile(path, "utf8"), before);
	const reopened = SessionManager.open(session.getSessionFile()!);
	const mismatchedCwd = harness(reopened);
	mismatchedCwd.ctx.cwd = join(directory, "other-project");
	await mismatchedCwd.emit("before_agent_start", { prompt: approval, systemPrompt: "Operator" });
	assert(!mismatchedCwd.active().includes("section_append_target"));
	const foreign = harness(reopened, "gemma-4");
	await foreign.emit("before_agent_start", { prompt: approval, systemPrompt: "Operator" });
	assert(!foreign.active().includes("section_append_target"));
	const second = harness(reopened);
	const event = { prompt: approval, systemPrompt: "Operator" };
	await second.emit("before_agent_start", event);
	assert.equal(event.prompt, approval);
	assert(second.active().includes("section_append_target"));
	assert(!second.active().includes("section_edit"));
	assert(second.active().includes("read") && second.active().includes("bash"));
	const providerPayload = { messages: [{ role: "user", content: approval }], tools: second.active().map(name => ({
		type: "function", function: { name, parameters: second.tools.get(name)?.parameters },
	})) };
	const selected = await second.emit("before_provider_request", { payload: providerPayload });
	assert.equal(selected.tool_choice.function.name, "section_append_target");
	assert.equal(selected.tools, providerPayload.tools);
	const refused = await second.emit("tool_call", { toolName: "read", input: { path } });
	assert.equal(refused.block, true); assert.match(refused.reason, /not executed/);
	assert.equal(await second.emit("tool_call", { toolName: "section_append_target", input: {} }), undefined);
	reopened.appendMessage({ role: "user", content: [{ type: "text", text: approval }], timestamp: 4 });
	const edited = await second.tools.get("section_append_target").execute("append", {}, undefined, undefined, second.ctx);
	assert.equal(await readFile(path, "utf8"), before.replace("Existing text.\n", "Existing text.\n\nKeep: literal **content**.\n"));
	const checked = await second.emit("tool_result", { toolName: "section_append_target", ...edited, isError: false });
	assert.equal(checked.details.verification.verified, true);
	assert.equal(checked.details.verification.report.hash, edited.details.hash);
	assert.equal(checked.details.verification.report.status, "clean");
	assert.equal(await second.emit("before_provider_request", { payload: providerPayload }), undefined);
	assert.equal(await second.emit("tool_call", { toolName: "read", input: { path } }), undefined);
	await assert.rejects(() => second.tools.get("section_append_target").execute("repeat", {}, undefined, undefined, second.ctx), /already succeeded/);
	const third = harness(SessionManager.open(reopened.getSessionFile()!));
	await third.emit("before_agent_start", { prompt: approval, systemPrompt: "Operator" });
	assert(!third.active().includes("section_append_target"));
	// A real branch fork before the approval has no receipt from its sibling.
	reopened.branch(reopened.getBranch().find(entry => entry.type === "message" && entry.message.role === "user")!.id);
	const sibling = harness(reopened);
	await sibling.emit("before_agent_start", { prompt: approval, systemPrompt: "Operator" });
	assert(!sibling.active().includes("section_append_target"));
	// An independently resumed pending branch still inspects current bytes, and
	// refuses if they change after that inspection rather than replaying a write.
	const pending = SessionManager.create(directory, join(directory, "pending-sessions"));
	for (const message of messages()) pending.appendMessage(message);
	const stale = harness(SessionManager.open(pending.getSessionFile()!));
	await stale.emit("before_agent_start", { prompt: approval, systemPrompt: "Operator" });
	const changed = (await readFile(path, "utf8")).replace("Existing text.", "Externally changed paragraph.");
	await writeFile(path, changed);
	await assert.rejects(() => stale.tools.get("section_append_target").execute("stale", {}, undefined, undefined, stale.ctx), /hash|changed|match/i);
	assert.equal(await stale.emit("before_provider_request", { payload: providerPayload }), undefined);
	assert.equal(await readFile(path, "utf8"), changed);
	const final = JSON.parse((await execute(binary.path, ["check", path, "--json"])).stdout);
	assert.equal(final.status, "clean");
});
