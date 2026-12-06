import { withFileMutationQueue, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { randomBytes } from "node:crypto";
import { chmod, copyFile, readFile, rename, rm, stat, writeFile } from "node:fs/promises";
import { basename, dirname, join, resolve } from "node:path";
import type { TSchema } from "typebox";

import type { ResolvedBinary } from "./binary.ts";
import { prepareInvocation, READ_SUBCOMMAND, type ToolArguments } from "./normalize.ts";
import {
	askText, changedRegions, commitStaged, discardStaged, groundDocument, groundedParameters, plannerMessages, PlanRefusal,
	requestText, sha256, stagePlan, translatePlan, TOOL_PARAMETERS, type PlannerModel, type StagedPlan,
} from "./plan-profile.ts";
import { runIncise, type Exec } from "./runner.ts";
import { PROMPT_METADATA, STRUCTURAL_READ_SCHEMAS, type ToolSchema } from "./schemas.ts";

/*
 * Experimental opt-in profile (INCISE_PROFILE=consensus): one `markdown_edit` tool.
 *
 * Two independent methods solve the user's request on separate temporary copies:
 *   A. a grounded edit plan (the plan profile's planner, grammar-constrained);
 *   B. the standard Incise tools driven by the host in a short tool-call loop.
 * When both produce byte-identical changes the edit is saved automatically.
 * Otherwise nothing is saved without the user: an interactive session shows both
 * diffs and asks which to apply; a headless one returns both and saves nothing.
 * /incise-undo restores the bytes from before the last automatic or chosen save.
 */

export const CONSENSUS_TOOL_NAME = "markdown_edit";

export interface ChatMessage {
	role: string;
	content?: string | null;
	tool_calls?: Array<{ id: string; type?: string; function: { name: string; arguments: string } }>;
	tool_call_id?: string;
}
export type Complete = (model: PlannerModel, body: Record<string, unknown>, signal?: AbortSignal) => Promise<ChatMessage>;

/** One non-streaming chat completion against the session model's OpenAI-compatible endpoint. */
export const httpComplete: Complete = async (model, body, signal) => {
	if (model.api && model.api !== "openai-completions") throw new PlanRefusal("The consensus profile needs an OpenAI-compatible chat completions model.");
	const sampling = { ...(model.samplingParams ?? {}) };
	const response = await fetch(`${model.baseUrl.replace(/\/$/, "")}/chat/completions`, {
		method: "POST", signal,
		headers: { "content-type": "application/json", ...(model.headers ?? {}),
			...(process.env.INCISE_PLAN_API_KEY ? { authorization: `Bearer ${process.env.INCISE_PLAN_API_KEY}` } : {}) },
		body: JSON.stringify({ model: model.id, stream: false, ...sampling, ...body }),
	});
	if (!response.ok) throw new Error(`The model request failed with HTTP ${response.status}. Nothing was saved.`);
	const parsed = await response.json() as { choices?: Array<{ message?: ChatMessage }> };
	return parsed.choices?.[0]?.message ?? { role: "assistant", content: "" };
};

// ------------------------------------------------------------------ method A: grounded plan

export type MethodOutcome =
	| { kind: "staged"; staged: StagedPlan }
	| { kind: "reply"; decision: "ask" | "answer"; text: string }
	| { kind: "failed"; reason: string };

export async function solveWithPlan(complete: Complete, model: PlannerModel, exec: Exec, binary: string,
	path: string, display: string, request: string, signal?: AbortSignal): Promise<MethodOutcome> {
	const g = await groundDocument(exec, binary, path, display, signal);
	const messages = plannerMessages(g, request);
	let reason = "No plan could be made.";
	for (let attempt = 0; attempt < 2; attempt++) {
		let plan: { decision?: unknown; message?: unknown; steps?: unknown } | undefined;
		try {
			const reply = await complete(model, { messages, max_tokens: 1500,
				response_format: { type: "json_schema", json_schema: { name: "plan", schema: groundedParameters(g) } } }, signal);
			try { plan = JSON.parse(reply.content ?? ""); } catch { throw new PlanRefusal("The planner did not return a valid plan."); }
			if (plan?.decision === "ask" || plan?.decision === "answer") {
				return { kind: "reply", decision: plan.decision, text: plan.decision === "ask" ? askText(plan.message) : String(plan.message ?? "") };
			}
			if (plan?.decision !== "edit") throw new PlanRefusal("The planner returned no decision.");
			return { kind: "staged", staged: await stagePlan(exec, binary, path, g.hash, translatePlan(structuredClone(plan.steps), g), signal) };
		} catch (error) {
			if (!(error instanceof PlanRefusal)) throw error;
			reason = error.message.replace(/^Nothing was applied\.\s*/, "");
			messages.push({ role: "assistant", content: JSON.stringify(plan ?? {}) },
				{ role: "user", content: `That plan was not saved. ${reason} Make a corrected plan for the same request. Change only what the request asks for.` });
		}
	}
	return { kind: "failed", reason };
}

// ------------------------------------------------------------------ method B: standard tools, host-driven

const READ_TOOL: ToolSchema = {
	name: "read",
	description: "Read the full text of the file.",
	parameters: { type: "object", properties: { path: { type: "string", description: "Path to the file." } }, required: ["path"] },
};

export function standardToolGuide(tools: ToolSchema[]): string {
	const lines = tools.flatMap(tool => PROMPT_METADATA[tool.name]?.guidelines ?? []);
	return "You edit Markdown files with the Incise tools. Inspect before editing, use the structured edit tools instead of rewriting " +
		"text, and follow any refusal's remedy. When the request is complete, reply in one short sentence without calling tools. " +
		"If the request tells you to ask the user, or a stated precondition is not met, reply with that question or report and do not edit.\n" +
		lines.map(line => `- ${line}`).join("\n");
}

function argvFor(name: string, operation: string, path: string, args: ToolArguments): string[] {
	const argv = [operation, path];
	if (!(name in READ_SUBCOMMAND) || ["table_get", "list_get", "frontmatter_get"].includes(name)) argv.push("--args", JSON.stringify(args));
	return argv;
}

export interface ToolLoopOutcome { staged?: StagedPlan; finalText: string; turns: number; calls: string[] }

/** Run the standard Incise tools against a temporary copy until the model stops calling tools. */
export async function solveWithTools(complete: Complete, model: PlannerModel, exec: Exec, binary: string, schemas: ToolSchema[],
	path: string, display: string, request: string, maxTurns = 8, signal?: AbortSignal): Promise<ToolLoopOutcome> {
	const temp = join(dirname(path), `.${basename(path)}.incise-b-${randomBytes(6).toString("hex")}`);
	await copyFile(path, temp);
	const before = await readFile(temp);
	const tools = [...schemas, READ_TOOL];
	const scrub = (text: string) => text.replaceAll(temp, display).replaceAll(basename(temp), basename(display));
	const messages: ChatMessage[] = [
		{ role: "system", content: standardToolGuide(tools) },
		{ role: "user", content: `In \`${display}\`: ${request}` },
	];
	const calls: string[] = [];
	const descriptions: string[] = [];
	let finalText = "";
	let turns = 0;
	try {
		for (; turns < maxTurns; turns++) {
			const reply = await complete(model, { messages, max_tokens: 1024, parallel_tool_calls: false,
				tools: tools.map(tool => ({ type: "function", function: { name: tool.name, description: tool.description, parameters: tool.parameters } })) }, signal);
			const toolCalls = reply.tool_calls ?? [];
			messages.push({ role: "assistant", content: reply.content ?? "", ...(toolCalls.length ? { tool_calls: toolCalls } : {}) });
			if (!toolCalls.length) { finalText = String(reply.content ?? ""); break; }
			for (const call of toolCalls) {
				calls.push(call.function.name);
				let content: string;
				try {
					const args = JSON.parse(call.function.arguments || "{}") as ToolArguments;
					if (call.function.name === "read") {
						content = (await readFile(temp)).toString("utf8");
					} else {
						const invocation = prepareInvocation(call.function.name, { ...args, path: temp }, dirname(temp));
						const result = await runIncise(exec, binary, argvFor(call.function.name, invocation.operation, temp, invocation.args), signal);
						if (result.code !== 0 || result.payload.ok === false) throw new Error(String(result.payload.error ?? `incise exited ${result.code}`));
						content = String(invocation.write ? result.payload.description ?? "" : result.payload.text ?? "");
						if (invocation.write && result.payload.changed) descriptions.push(scrub(content));
					}
				} catch (error) {
					content = error instanceof Error ? error.message : String(error);
				}
				messages.push({ role: "tool", tool_call_id: call.id, content: scrub(content) });
			}
		}
		const after = await readFile(temp);
		return { staged: { temp, descriptions, before, after }, finalText, turns, calls };
	} catch (error) {
		await rm(temp, { force: true });
		throw error;
	}
}

// ------------------------------------------------------------------ gate

export function diffText(before: Buffer, after: Buffer): string {
	return changedRegions(before.toString("utf8"), after.toString("utf8")).join("\n…\n");
}

/** Write chosen bytes atomically, only if the file still has the bytes both methods started from. */
async function writeIfUnchanged(path: string, expected: Buffer, bytes: Buffer): Promise<void> {
	if (!(await readFile(path)).equals(expected)) throw new Error("The file changed while the edit was being prepared. Nothing was saved.");
	const temp = join(dirname(path), `.${basename(path)}.incise-choice-${randomBytes(6).toString("hex")}`);
	await writeFile(temp, bytes);
	await chmod(temp, (await stat(path)).mode);
	await rename(temp, path);
}

export interface ConsensusOptions { complete?: Complete; schemas: ToolSchema[]; terminate?: boolean; maxTurns?: number }

export function installConsensusProfile(pi: ExtensionAPI, binary: ResolvedBinary, options: ConsensusOptions): void {
	const exec: Exec = pi.exec.bind(pi);
	const complete = options.complete ?? httpComplete;
	const terminate = options.terminate ?? true;
	const schemas = [...options.schemas.filter(s => s.name !== "table_get"), ...STRUCTURAL_READ_SCHEMAS,
		...options.schemas.filter(s => s.name === "table_get")];
	const undo = new Map<string, { before: Buffer; afterHash: string }>();
	let prompt = "";

	pi.on("before_agent_start", (event) => {
		prompt = "prompt" in event ? String(event.prompt ?? "") : "";
		return { systemPrompt: `${event.systemPrompt}\n\nFor any request that reads or changes a Markdown file, call ${CONSENSUS_TOOL_NAME} once with that file's path. ` +
			`It carries out the user's request exactly as they wrote it and reports the actual result. Do not edit Markdown with other tools.` };
	});

	pi.registerCommand("incise-undo", {
		description: "Restore the bytes a Markdown file had before its last Incise consensus save",
		handler: async (args, ctx) => {
			const target = args?.trim() ? resolve(ctx.cwd, args.trim().replace(/^@/, "")) : [...undo.keys()].pop();
			const entry = target ? undo.get(target) : undefined;
			if (!target || !entry) { ctx.ui.notify("Nothing to undo.", "info"); return; }
			await withFileMutationQueue(target, async () => {
				if (sha256(await readFile(target)) !== entry.afterHash) {
					ctx.ui.notify("The file changed after that save; it was not restored.", "warning");
					return;
				}
				await writeIfUnchanged(target, await readFile(target), entry.before);
				undo.delete(target);
				ctx.ui.notify(`Restored ${target}.`, "info");
			});
		},
	});

	pi.registerTool({
		name: CONSENSUS_TOOL_NAME,
		label: CONSENSUS_TOOL_NAME,
		description: "Carry out the user's request on one Markdown file. Two independent Incise methods prepare the change; it is saved " +
			"only when they agree exactly, otherwise the user chooses. It also asks the user when the request is ambiguous or needs approval, " +
			"and answers questions about the file.",
		promptSnippet: "Read or change a Markdown file through Incise consensus",
		parameters: TOOL_PARAMETERS as unknown as TSchema,
		async execute(_id, params, signal, _onUpdate, ctx) {
			const display = String((params as { path?: string }).path ?? "").replace(/^@/, "");
			const path = resolve(ctx.cwd, display);
			const model = ctx.model as PlannerModel | undefined;
			if (!model?.baseUrl) throw new Error("The consensus profile needs the active model's endpoint. Nothing was saved.");
			const request = requestText(prompt);
			if (!request) throw new Error("There is no user request to carry out. Nothing was saved.");
			return withFileMutationQueue(path, async () => {
				const before = await readFile(path);
				const failure = (error: unknown) => error instanceof Error ? error.message : String(error);
				let a: MethodOutcome;
				try {
					a = await solveWithPlan(complete, model, exec, binary.path, path, display, request, signal);
				} catch (error) {
					if (signal?.aborted) throw error;
					a = { kind: "failed", reason: `The plan method failed: ${failure(error)}` };
				}
				if (a.kind === "reply") {
					return { content: [{ type: "text", text: a.text }], details: { changed: false, route: a.decision, path }, terminate };
				}
				let b: ToolLoopOutcome | undefined;
				let bFailure: string | undefined;
				try {
					try {
						b = await solveWithTools(complete, model, exec, binary.path, schemas, path, display, request, options.maxTurns ?? 8, signal);
					} catch (error) {
						if (signal?.aborted) throw error;
						bFailure = `The tool method failed: ${failure(error)}`;
					}
					const aAfter = a.kind === "staged" && a.staged.before.equals(before) ? a.staged.after : undefined;
					const bAfter = b?.staged && b.staged.before.equals(before) ? b.staged.after : undefined;
					const agreed = aAfter !== undefined && bAfter !== undefined && !aAfter.equals(before) && aAfter.equals(bAfter);
					const record = (after: Buffer) => undo.set(path, { before, afterHash: sha256(after) });
					if (agreed) {
						const result = await commitStaged(path, (a as { staged: StagedPlan }).staged);
						record(aAfter!);
						const check = await runIncise(exec, binary.path, ["check", path], signal);
						const status = String((check.payload as Record<string, unknown>).status ?? "unknown");
						const lines = result.descriptions.map((d, i) => `${i + 1}. ${d}`).join("\n");
						return { content: [{ type: "text", text: `Saved \`${display}\`; two independent methods made identical changes:\n${lines}\nIncise check: ${status}. Use /incise-undo to restore the previous version.` }],
							details: { changed: true, route: "agreed", hash: result.hash, path, check: { status } }, terminate };
					}
					const candidates: Array<{ label: string; after: Buffer }> = [];
					if (aAfter && !aAfter.equals(before)) candidates.push({ label: "A", after: aAfter });
					if (bAfter && !bAfter.equals(before) && !(aAfter && aAfter.equals(bAfter))) candidates.push({ label: "B", after: bAfter });
					const notes = [a.kind === "failed" ? a.reason : "", bFailure ?? ""].filter(Boolean);
					if (!candidates.length) {
						const text = `Nothing was saved: neither method produced a change to \`${display}\`.${notes.length ? ` ${notes.join(" ")}` : ""}${b?.finalText ? `\n${b.finalText}` : ""}`;
						return { content: [{ type: "text", text }], details: { changed: false, route: "no-change", path, failures: notes }, terminate };
					}
					const heading = candidates.length === 1
						? `Only one method prepared a change to \`${display}\`${notes.length ? ` (${notes.join(" ")})` : ""}, so it was not saved automatically.`
						: `The two methods prepared different changes to \`${display}\`.`;
					const shown = candidates.map((c, i) => `Option ${i + 1}:\n${diffText(before, c.after)}`).join("\n\n");
					if (ctx.hasUI) {
						const labels = candidates.map((_, i) => `Apply option ${i + 1}`);
						const choice = await ctx.ui.select(`${heading} Nothing is saved yet.\n\n${shown}`, [...labels, "Apply neither"]);
						const picked = choice ? labels.indexOf(choice) : -1;
						if (picked >= 0) {
							await writeIfUnchanged(path, before, candidates[picked].after);
							record(candidates[picked].after);
							return { content: [{ type: "text", text: `Saved option ${picked + 1}, chosen by the user, to \`${display}\`:\n${diffText(before, candidates[picked].after)}\nUse /incise-undo to restore the previous version.` }],
								details: { changed: true, route: "user-choice", choice: candidates[picked].label, hash: sha256(candidates[picked].after), path }, terminate };
						}
						return { content: [{ type: "text", text: "Nothing was saved; the user chose neither option." }],
							details: { changed: false, route: "user-declined", path }, terminate };
					}
					return { content: [{ type: "text", text: `Nothing was saved. ${heading}\n\n${shown}\n\nWhich option should I apply, if either?` }],
						details: { changed: false, route: "escalated", path, failures: notes, candidates: candidates.map(c => ({ label: c.label, hash: sha256(c.after) })) }, terminate };
				} finally {
					if (a.kind === "staged") await discardStaged(a.staged);
					if (b?.staged) await rm(b.staged.temp, { force: true });
				}
			});
		},
	});
}
