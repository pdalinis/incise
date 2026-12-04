import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

import type { ResolvedBinary } from "./binary.ts";
import { genericChange, remedy } from "./markdown-guard.ts";
import { policyAllowsTool, policyToolRefusal, senseNovaRequestPolicy, type PreparedRequestPolicy } from "./request-policy.ts";
import { runIncise } from "./runner.ts";
import { mellumArgumentRemedy } from "./mellum-arguments.ts";

export const MELLUM_COMPLETION = "The Incise operation has completed. Report only the change or read result " +
	"established by its actual result, in one short sentence unless the user requested more detail. " +
	"Do not infer original values, positions, counts or hierarchy that the result does not establish. " +
	"Do not reconstruct the document or repeat the completed edit. Complete any remaining requested steps.";

export function installMellumWorkflow(
	pi: ExtensionAPI,
	binary: ResolvedBinary,
	enabled: (ctx: { model?: { id?: string } }) => boolean,
	policyState: () => { policy: PreparedRequestPolicy | undefined } | undefined,
	preparedRemedy: (name: string) => string | undefined,
): void {
	let prompt = "";
	pi.on("before_agent_start", (event, ctx) => {
		prompt = "prompt" in event ? event.prompt : "";
		if (!enabled(ctx)) return;
		const guidance = "Use Incise for structured Markdown edits. Its host performs structural inspection " +
			"before edits and checks resulting bytes; receipts describe host actions, not model-issued calls. " +
			"A structural check does not prove that every requested edit is complete. Report actual changes " +
			"and literal check status, preserving exact user-provided text and JSON value types. " +
			"For a new child section, explicitly use first-child or last-child relative to its existing parent; " +
			"before and after create siblings. When deleting a section, subtree=true also authorizes deleting " +
			"its descendants, and is required if the user explicitly requests that complete deletion. " +
			"Wait when approval is required and finish all requested steps before claiming completion.";
		if (event.systemPromptOptions && event.systemPromptOptions.forceSystemPrompt === undefined) {
			event.systemPromptOptions.sections.incise_workflow = guidance;
			return;
		}
		return { systemPrompt: `${event.systemPrompt}\n\n${guidance}` };
	});
	pi.on("tool_call", async (event, ctx) => {
		if (!enabled(ctx)) return;
		const resolved = policyState();
		const policy = resolved ? resolved.policy : senseNovaRequestPolicy(prompt);
		if (policy && !policyAllowsTool(event.toolName, event.input)) {
			return { block: true, reason: policyToolRefusal(policy) };
		}
		if (event.input && typeof event.input === "object" && !Array.isArray(event.input)) {
			const refusal = mellumArgumentRemedy(prompt, event.toolName, event.input as Record<string, unknown>);
			if (refusal) return { block: true, reason: refusal };
		}
		if (!["edit", "write", "patch", "write_file"].includes(event.toolName)) return;
		const args = event.input as Record<string, unknown>;
		const path = args.path ?? args.file_path;
		if (typeof path !== "string" || !/\.(?:md|markdown)$/i.test(path)) return;
		const prepared = preparedRemedy(event.toolName);
		if (prepared) return { block: true, reason: prepared };
		let before = "", exists = true;
		try { before = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await readFile(resolve(ctx.cwd, path))); }
		catch (error) {
			if ((error as NodeJS.ErrnoException).code === "ENOENT") exists = false;
			else return { block: true, reason: "Cannot inspect these Markdown bytes safely. Use the Incise structural readers before editing." };
		}
		const family = genericChange(event.toolName, args, before, exists);
		if (family) return { block: true, reason: remedy(family) };
	});
	pi.on("tool_result", async (event, ctx) => {
		if (!enabled(ctx) || event.isError || !event.details || typeof event.details !== "object") return;
		const details = event.details as Record<string, unknown>;
		if (details.changed !== true || typeof details.path !== "string" || typeof details.hash !== "string") return;
		if (!["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName) && typeof details.route !== "string") return;
		let verification: Record<string, unknown>, text: string;
		try {
			const checked = await runIncise(pi.exec.bind(pi), binary.path, ["check", details.path]);
			const report = checked.payload;
			const verified = checked.code === 0 && report.hash === details.hash && report.schema_version === 1 &&
				["clean", "info", "warning", "error"].includes(String(report.status)) && Array.isArray(report.findings);
			verification = { source: "incise-check", verified, exitCode: checked.code, report };
			text = verified ? `Incise check: ${report.status}; ${(report.findings as unknown[]).length} finding(s), at the resulting file hash. No repairs applied.` :
				"The edit succeeded, but its resulting bytes could not be verified by incise check. Do not claim validation.";
		} catch (error) {
			verification = { source: "incise-check", verified: false, error: String(error) };
			text = "The edit succeeded, but incise check could not run. Do not claim validation.";
		}
		return { content: [...event.content, { type: "text", text: "\n" + text }], details: { ...details, verification } };
	});
}
