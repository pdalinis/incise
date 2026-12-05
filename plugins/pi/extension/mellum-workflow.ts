import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

import type { ResolvedBinary } from "./binary.ts";
import { genericChange, remedy, type Family } from "./markdown-guard.ts";
import { policyAllowsTool, policyToolRefusal, senseNovaRequestPolicy, type PreparedRequestPolicy } from "./request-policy.ts";
import { runIncise } from "./runner.ts";
import { mellumArgumentRemedy, mellumCheckboxAppendRemedy } from "./mellum-arguments.ts";
import { MELLUM_ACTION_NAMES, mellumBaseCall } from "./mellum-tools.ts";
import { mellumRecoveryRequest, mellumPreparedRequest, mellumSerialRequest, mellumFragmentFamily } from "./mellum-recovery.ts";
import type { MellumGrounding } from "./mellum-grounding.ts";

export const MELLUM_COMPLETION = "The Incise operation has completed. Report only the change or read result " +
	"established by its actual result, in one short sentence unless the user requested more detail. " +
	"Do not infer original values, positions, counts or hierarchy that the result does not establish. " +
	"Do not reconstruct the document or repeat the completed edit. Complete any remaining requested steps.";

export const MELLUM_LEVEL_COMPLETION = "The level numbers above refer to the addressed heading. " +
	"Descendants keep their relative levels when moved as a subtree; they are not all assigned that same level.";

export function installMellumWorkflow(
	pi: ExtensionAPI,
	binary: ResolvedBinary,
	enabled: (ctx: { model?: { id?: string } }) => boolean,
	policyState: () => { policy: PreparedRequestPolicy | undefined } | undefined,
	preparedRemedy: (name: string) => string | undefined,
	preparedWriteBinding?: () => string | undefined,
	grounding?: MellumGrounding,
): void {
	let prompt = "";
	let pendingRecovery: Family | undefined;
	const proseEdits = new Map<string, { path: string; hash?: string }>();
	const actionNames = new Set<string>(MELLUM_ACTION_NAMES);
	const availableRemedy = (text: string): string => {
		if (typeof pi.getActiveTools !== "function") return text;
		const active = pi.getActiveTools();
		for (const family of ["table","list","section","frontmatter"]) {
			const base = `${family}_edit`;
			if (active.includes(base)) continue;
			const names = MELLUM_ACTION_NAMES.filter(name => name.startsWith(family+"_") && active.includes(name));
			if (names.length) text = text.replaceAll(base,names.join(" or "));
		}
		return text;
	};
	pi.on("before_agent_start", (event, ctx) => {
		prompt = "prompt" in event ? event.prompt : "";
		proseEdits.clear();
		pendingRecovery = undefined;
		if (!enabled(ctx)) return;
		grounding?.reset(prompt,ctx.cwd);
		const guidance = "Use Incise for structured Markdown edits. Its host performs structural inspection " +
			"before edits and checks resulting bytes; receipts describe host actions, not model-issued calls. " +
			"A structural check does not prove that every requested edit is complete. Report actual changes " +
			"and literal check status, preserving exact user-provided text and JSON value types. " +
			"In this Mellum profile, md_outline supplies complete section paths and md_lists also supplies exact item text. " +
			"Copy those addresses and texts; sibling entries do not extend the preceding path. " +
			"When action-named tools are offered, choose the requested operation by its name: table_delete_row removes a row, " +
			"list_set_checked changes an existing checkbox, list_remove_item removes an item, and section_set_level changes a heading's level. " +
			"Adding content or renaming text does not perform those operations. New list item text is one unmarked line. " +
			"For a new child section, explicitly use first-child or last-child relative to its existing parent; " +
			"before and after create siblings. Use the advertised list tool for insertions into existing lists; " +
			"section body append does not place an item within a list. When deleting a section, subtree=true also authorizes deleting " +
			"its descendants, and is required if the user explicitly requests that complete deletion. " +
			"Issue at most one tool call in each assistant reply. Wait for its result before selecting the next operation, including for multi-step requests. " +
			"Wait when approval is required and finish all requested steps before claiming completion.";
		if (event.systemPromptOptions && event.systemPromptOptions.forceSystemPrompt === undefined) {
			event.systemPromptOptions.sections.incise_workflow = guidance;
			return;
		}
		return { systemPrompt: `${event.systemPrompt}\n\n${guidance}` };
	});
	pi.on("before_provider_request", (event, ctx) => {
		if (!enabled(ctx)) return;
		const choose = () => {
			const narrowed = grounding?.narrow(event.payload);
			const serial = mellumSerialRequest(narrowed ?? event.payload);
			const payload = serial ?? narrowed ?? event.payload;
			const inspection = grounding?.staleReadRequest(payload);
			if (inspection) return inspection;
			const prepared = mellumPreparedRequest(policyState()?.policy ? undefined : preparedWriteBinding?.(), payload);
			if (prepared) return prepared;
			if (!pendingRecovery) return serial ?? narrowed;
			const request = mellumRecoveryRequest(payload, pendingRecovery);
			if (request) pendingRecovery = undefined; // One bounded selection; never synthesize edit arguments.
			return request ?? serial ?? narrowed;
		};
		return grounding ? grounding.preload(event.payload,pi.exec.bind(pi),binary.path).then(choose) : choose();
	});
	pi.on("tool_call", async (event, ctx) => {
		if (!enabled(ctx)) return;
		const clarification=grounding?.clarificationPending();
		if (clarification && !policyAllowsTool(event.toolName,event.input))
			return {block:true,reason:policyToolRefusal({mode:"read-only",context:clarification})};
		if (pendingRecovery && (mellumBaseCall(event.toolName,{})?.name ?? event.toolName) === `${pendingRecovery}_edit`) pendingRecovery = undefined;
		const resolved = policyState();
		const policy = resolved ? resolved.policy : senseNovaRequestPolicy(prompt);
		if (policy && !policyAllowsTool(event.toolName, event.input)) {
			return { block: true, reason: policyToolRefusal(policy) };
		}
		if (event.input && typeof event.input === "object" && !Array.isArray(event.input)) {
			const bound = mellumBaseCall(event.toolName, event.input as Record<string, unknown>);
			const genericMarkdown = ["edit", "write", "patch", "write_file"].includes(event.toolName) &&
				/\.(?:md|markdown)$/i.test(String((event.input as Record<string, unknown>).path ?? (event.input as Record<string, unknown>).file_path ?? ""));
			if (bound || genericMarkdown || ["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName)) {
				const prepared = preparedRemedy(event.toolName);
				if (prepared) return { block: true, reason: prepared };
			}
			const refusal = mellumArgumentRemedy(prompt, bound?.name ?? event.toolName, bound?.args ?? event.input as Record<string, unknown>);
			if (refusal) {
				if (mellumCheckboxAppendRemedy(prompt, bound?.name ?? event.toolName, bound?.args ?? event.input as Record<string, unknown>)) pendingRecovery = "list";
				else if (["edit", "write", "patch", "write_file"].includes(event.toolName)) pendingRecovery = "section";
				return { block: true, reason: availableRemedy(refusal) };
			}
		}
		if (!["edit", "write", "patch", "write_file"].includes(event.toolName)) return;
		const args = event.input as Record<string, unknown>;
		const path = args.path ?? args.file_path;
		if (typeof path !== "string" || !/\.(?:md|markdown)$/i.test(path)) return;
		let before = "", exists = true;
		try { before = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await readFile(resolve(ctx.cwd, path))); }
		catch (error) {
			if ((error as NodeJS.ErrnoException).code === "ENOENT") exists = false;
			else return { block: true, reason: "Cannot inspect these Markdown bytes safely. Use the Incise structural readers before editing." };
		}
		const family = genericChange(event.toolName, args, before, exists) ?? mellumFragmentFamily(event.toolName,args);
		if (family) {
			pendingRecovery = family;
			return { block: true, reason: availableRemedy(remedy(family)) };
		}
		proseEdits.set(event.toolCallId, { path: resolve(ctx.cwd, path),
			...(exists ? { hash: createHash("sha256").update(before).digest("hex") } : {}) });
	});
	pi.on("tool_result", async (event, ctx) => {
		const prose = proseEdits.get(event.toolCallId);
		proseEdits.delete(event.toolCallId);
		if (!enabled(ctx) || event.isError) return;
		let details = event.details && typeof event.details === "object" ? event.details as Record<string, unknown> : {};
		if (prose) {
			try {
				const hash = createHash("sha256").update(await readFile(prose.path)).digest("hex");
				details = { ...details, path: prose.path, hash, changed: hash !== prose.hash, mutationSource: "generic-prose-edit" };
			} catch {
				return { content: [...event.content, { type: "text", text: "The edit returned successfully, but its resulting file could not be read for validation. Do not claim validation." }] };
			}
		}
		if (details.changed !== true || typeof details.path !== "string" || typeof details.hash !== "string") return;
		if (!prose && !actionNames.has(event.toolName) && !["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName) && typeof details.route !== "string") return;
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
		const fallback = Boolean(prose) || actionNames.has(event.toolName) ||
			["table_edit","list_edit","section_edit","frontmatter_edit"].includes(event.toolName);
		const levelChange = event.toolName === "section_set_level" || details.route === "section-set-level-target" ||
			(event.toolName === "section_edit" && event.input?.action === "set-level");
		return { content: [...event.content, { type: "text", text: "\n" + text +
			(verification.verified && levelChange ? "\n" + MELLUM_LEVEL_COMPLETION : "") +
			(verification.verified && fallback ? "\n" + MELLUM_COMPLETION : "") }], details: { ...details, verification } };
	});
}
