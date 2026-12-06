import { miniCpm5ExistingCodePaths } from "./minicpm5-code-paths.ts";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import type { ResolvedBinary } from "./binary.ts";
import { genericChange, remedy, type Family } from "./markdown-guard.ts";
import { policyAllowsTool, policyToolRefusal, senseNovaRequestPolicy, type PreparedRequestPolicy } from "./request-policy.ts";
import { runIncise } from "./runner.ts";
import { WORKFLOW_GUIDANCE } from "./workflow-inspection.ts";
import { typedAssignments, mismatch, listText, listMismatch } from "./intent-values.ts";
import { STRICT_PREPARED_WRITES, ToolOnlyRuntime, toolOnlyRequested } from "./tool-only.ts";
import { isMiniCpm5MoeModel } from "./profiles.ts";
import { MELLUM_ACTION_NAMES } from "./mellum-tools.ts";
import { miniCpm5InsertRefusal, miniCpm5Assignments, miniCpm5ScalarValue, miniCpm5ProseOnly, miniCpm5FirstFamily, miniCpm5ActiveRemedy, miniCpm5CodeFiles, MINICPM5_CODE_PATH_GUIDANCE } from "./minicpm5-arguments.ts";
import { miniCpm5DeleteRefusal } from "./minicpm5-sections.ts";

/** Normalize only an explicit standalone Markdown file context for internal routing. */
export function senseNovaRoutingPrompt(prompt: string): string {
	return prompt.replace(/^in[ \t]+(@?(?:`[^`\r\n]+\.md`|[A-Za-z0-9_./-]+\.md))\.[ \t]*\r?\n[ \t]*\r?\n/i,
		(_frame, path: string) => `In ${path}, `);
}

export function requestFamily(prompt: string): Family | undefined {
	const words = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(?:^|[.!?]\s+)(?:preserve|keep)\b[^.!?]*/gi, " ");
	const families = ([
		["frontmatter", /\bfrontmatter\b/i], ["table", /\btables?\b/i],
		["list", /\b(?:lists?|tasks?|checkbox(?:es)?)\b/i], ["section", /\b(?:sections?|subsections?|headings?)\b/i],
	] as const).filter(([, pattern]) => pattern.test(words)).map(([family]) => family);
	return families.length === 1 ? families[0] : undefined;
}

export function familyTools(names: readonly string[], family?: Family): string[] {
	return names.filter(name => !family || !["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(name) || name === `${family}_edit`);
}

/** Select an existing read-only approval action only for a simple approval turn. */
export function approvalRequestPayload(prompt: string, payload: unknown): Record<string, unknown> | undefined {
	if (!senseNovaRequestPolicy(prompt)?.approvalRequired || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
	// Compound requests must retain their inspection, preview and explanation work.
	if (/\b(?:read|inspect|show|display|preview|verify|check|examine|look|print|explain|describe|summari[sz]e|compare|search|find|count|calculate|report|tell|identify|list|first|then|also)\b/i.test(instructions)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	if (!Array.isArray(request.messages) || !Array.isArray(request.tools)) return;
	if (!request.tools.some(tool => tool?.type === "function" && tool.function?.name === "approval_request_target")) return;
	return { ...request, tool_choice: { type: "function", function: { name: "approval_request_target" } } };
}

/** Select only the existing host-resolved read binding; leave every payload field intact. */
export function boundTableReadPayload(binding: string | undefined, payload: unknown): Record<string, unknown> | undefined {
	if (binding !== "table_query" || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	if (!Array.isArray(request.messages) || !Array.isArray(request.tools)) return;
	if (!request.tools.some(tool => tool?.type === "function" && tool.function?.name === binding)) return;
	return { ...request, tool_choice: { type: "function", function: { name: binding } } };
}

/** Select only a current, explicitly approved, argument-free append binding. */
export function approvedAppendPayload(binding: string | undefined, payload: unknown): Record<string, unknown> | undefined {
	if (binding !== "section_append_target" || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	if (!Array.isArray(request.messages) || !Array.isArray(request.tools)) return;
	const tool = request.tools.find(tool => tool?.type === "function" && tool.function?.name === binding)?.function;
	if (tool?.parameters?.type !== "object" || !tool.parameters.properties ||
		Object.keys(tool.parameters.properties).length || tool.parameters.additionalProperties !== false) return;
	return { ...request, tool_choice: { type: "function", function: { name: binding } } };
}

/** Select a complete write only when the active host binding owns every argument. */
export function preparedWritePayload(binding: string | undefined, payload: unknown, allowCompleteCompound = false): Record<string, unknown> | undefined {
	if (!binding || !(STRICT_PREPARED_WRITES.has(binding) || allowCompleteCompound && binding === "literal_compound_target") || !payload || typeof payload !== "object" || Array.isArray(payload)) return;
	const request = payload as Record<string, unknown>;
	if (request.tool_choice !== undefined && request.tool_choice !== "auto") return;
	if (!Array.isArray(request.messages) || !Array.isArray(request.tools)) return;
	const matches = request.tools.filter(tool => tool?.type === "function" && tool.function?.name === binding);
	const schema = matches.length === 1 ? matches[0].function.parameters : undefined;
	if (!schema || schema.type !== "object" || !schema.properties || typeof schema.properties !== "object" || Array.isArray(schema.properties) ||
		Object.keys(schema.properties).length || schema.additionalProperties !== false ||
		(schema.required !== undefined && (!Array.isArray(schema.required) || schema.required.length))) return;
	return { ...request, tool_choice: { type: "function", function: { name: binding } } };
}

/** Classify literal CLI invocations only; this is a workflow guard, not a shell sandbox. */
export function inciseCliMutations(command: unknown): string[] {
	if (typeof command !== "string") return [];
	const segments: string[][] = [[]];
	let word = "", started = false, quote = "";
	const flush = () => { if (started) segments.at(-1)!.push(word); word = ""; started = false; };
	for (let i = 0; i < command.length; i++) {
		const char = command[i];
		if (char === "\\" && quote !== "'") {
			const next = command[i + 1];
			if (next === undefined) return [];
			// In double quotes, a backslash only escapes these shell characters.
			if (!quote || '$`"\\\n'.includes(next)) {
				i++; if (next !== "\n") { word += next; started = true; } continue;
			}
		}
		if (quote) { if (char === quote) quote = ""; else word += char; started = true; continue; }
		if (char === "'" || char === '"') { quote = char; started = true; continue; }
		// Here-documents contain non-command lines; leave opaque shell programs alone.
		if (char === "<" && command[i + 1] === "<") return [];
		if (char === "#" && !started) { while (i < command.length && command[i] !== "\n") i++; flush(); segments.push([]); continue; }
		if (";&|()\n".includes(char)) { flush(); segments.push([]); continue; }
		if (/\s/.test(char)) { flush(); continue; }
		word += char; started = true;
	}
	if (quote) return [];
	flush();
	const mutations = new Set([
		"table-add-row", "table-update-cell", "table-delete-row", "table-delete", "table-realign",
		"list-add-item", "list-remove-item", "list-set-checked",
		"section-append", "section-replace-body", "section-insert", "section-delete", "section-rename", "section-set-level",
		"frontmatter-set", "frontmatter-delete",
	]);
	return segments.flatMap(tokens => {
		let i = 0;
		while (/^[A-Za-z_][A-Za-z_0-9]*=/.test(tokens[i] ?? "")) i++;
		if (tokens[i] === "env") {
			i++; if (tokens[i] === "--") i++;
			while (/^[A-Za-z_][A-Za-z_0-9]*=/.test(tokens[i] ?? "")) i++;
		}
		if (["command", "exec"].includes(tokens[i])) { i++; if (tokens[i] === "--") i++; }
		const executable = tokens[i++];
		if (!executable || !(executable.split("/").at(-1) === "incise" || ["$INCISE_BIN", "${INCISE_BIN}"].includes(executable))) return [];
		const action = tokens[i++];
		if (!mutations.has(action)) return [];
		for (; i < tokens.length; i++) {
			const arg = tokens[i];
			if (["--help", "-h", "--dry-run"].includes(arg)) return [];
			if (arg === "--") break;
			// All other long options take a value except the CLI's boolean switches.
			if (arg.startsWith("--") && !arg.includes("=") && !["--confirm", "--overwrite", "--quiet", "--json"].includes(arg)) i++;
		}
		return [action];
	});
}

export function installSenseNovaWorkflow(pi: ExtensionAPI, binary: ResolvedBinary,
	preparedRemedy?: (name: string) => string | undefined,
	policyState?: () => { policy: PreparedRequestPolicy | undefined } | undefined,
	preparedReadBinding?: () => string | undefined,
	approvedFollowupBinding?: () => string | undefined,
	preparedWriteBinding?: () => string | undefined): void {
	let prompt = "";
	let approvalOnly = false;
	let readBindingOnly: string | undefined;
	let approvedBindingOnly: string | undefined;
	let writeBindingOnly: string | undefined;
	let proseReceipt: { path: string; hash: string; description: string; status: string; findings: unknown[] } | undefined;
	let firstEditCompleted = false;
	let strictRefusal: string | undefined;
	const strictRuntime = new ToolOnlyRuntime();
	const strictFailure = (error: unknown, ctx: ExtensionContext): never => {
		strictRefusal = error instanceof Error ? error.message : String(error);
		ctx.abort();
		throw new Error(strictRefusal);
	};
	const strictAction = (payload: Record<string, unknown>, ctx: ExtensionContext) => {
		const fail = (error: unknown): never => strictFailure(error, ctx);
		try {
			if (!toolOnlyRequested()) return payload;
			if (!ctx.model) throw new Error("No model is available for strict Incise actions.");
			return strictRuntime.prepare(payload, ctx.model, ctx.signal).catch(fail);
		} catch (error) { return fail(error); }
	};
	const enabled = (model?: { id: string }) => isMiniCpm5MoeModel(model) ||
		model?.id === "sensenova-loop-9b-q8" && pi.getActiveTools().some(name => ["bash", "edit", "write"].includes(name));

	pi.on("before_agent_start", (event, ctx) => {
		prompt = "prompt" in event ? event.prompt : "";
		approvalOnly = false;
		readBindingOnly = undefined;
		approvedBindingOnly = undefined;
		writeBindingOnly = undefined;
		proseReceipt = undefined;
		firstEditCompleted = false;
		strictRefusal = undefined;
		if (!enabled(ctx?.model) || !("prompt" in event)) return;
		let guidance = isMiniCpm5MoeModel(ctx.model) ? WORKFLOW_GUIDANCE.replaceAll("frontmatter_edit", "frontmatter_set") +
			"\nUse only currently advertised tool names. Addresses are objects: table={heading:\"Services\"}, section={heading:\"Guide\"}, list={heading:\"Plan\"}. Heading text omits # markers. For section_insert, new_heading is required separately from body. Create child headings with separate section_insert calls; do not put headings in body. Complete every requested step before reporting success. A refused call performed no edit." : WORKFLOW_GUIDANCE;
		if (isMiniCpm5MoeModel(ctx.model) && miniCpm5CodeFiles(prompt)) guidance += "\n" + MINICPM5_CODE_PATH_GUIDANCE + "\n" + miniCpm5ExistingCodePaths(prompt, ctx.cwd);
		if (event.systemPromptOptions && event.systemPromptOptions.forceSystemPrompt === undefined) {
			event.systemPromptOptions.sections.incise_workflow = guidance;
			return;
		}
		return { systemPrompt: `${event.systemPrompt}\n\n${guidance}` };
	});
	pi.on("before_provider_request", (event, ctx) => {
		approvalOnly = false;
		readBindingOnly = undefined;
		approvedBindingOnly = undefined;
		writeBindingOnly = undefined;
		if (!enabled(ctx.model)) return;
		if (isMiniCpm5MoeModel(ctx.model) && miniCpm5ProseOnly(prompt)) {
			const payload = event.payload as Record<string, unknown>;
			if (proseReceipt) {
				try {
					if (createHash("sha256").update(readFileSync(proseReceipt.path)).digest("hex") === proseReceipt.hash && Array.isArray(payload.messages)) {
						const updated = { ...payload, tools: [], messages: [...payload.messages, { role: "user", content: "The native paragraph edit returned successfully and Incise checked its resulting bytes. Briefly report this actual receipt and its literal check status. No further tool calls are needed. Receipt: " + JSON.stringify(proseReceipt) }] };
						delete (updated as Record<string, unknown>).tool_choice;
						return updated;
					}
				} catch { /* An unavailable or stale receipt cannot finish the edit. */ }
				proseReceipt = undefined;
			}
			if (Array.isArray(payload.messages)) return { ...payload, messages: [...payload.messages, { role: "user", content: "This turn requests a literal change inside one existing paragraph. Read that paragraph, then use the native edit tool for only the requested replacement. Preserve all other bytes. No section body replacement or structural change is requested." }] };
		}

		const updated = pi.getActiveTools().includes("approval_request_target") ? approvalRequestPayload(prompt, event.payload) : undefined;
		approvalOnly = updated !== undefined;
		if (updated) return strictAction(updated, ctx);
		const approvedBinding = approvedFollowupBinding?.();
		if (approvedBinding && pi.getActiveTools().includes(approvedBinding)) {
			const selected = approvedAppendPayload(approvedBinding, event.payload);
			if (selected) { approvedBindingOnly = approvedBinding; return strictAction(selected, ctx); }
		}
		const binding = preparedReadBinding?.();
		const read = binding && pi.getActiveTools().includes(binding) ? boundTableReadPayload(binding, event.payload) : undefined;
		if (read) readBindingOnly = binding;
		if (read) return strictAction(read, ctx);
		const writeBinding = preparedWriteBinding?.();
		if (!writeBinding || !pi.getActiveTools().includes(writeBinding)) return;
		try { if (!isMiniCpm5MoeModel(ctx.model) && !toolOnlyRequested()) return; }
		catch (error) { return strictFailure(error, ctx); }
		const instructions = prompt
			.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
			.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
			.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, " ");
		// A terminal edit receipt does not satisfy additional requested inspection or explanation.
		const completeCompound = isMiniCpm5MoeModel(ctx.model) && writeBinding === "literal_compound_target";
		if (!completeCompound && (!instructions.trim() || /\b(?:read|inspect|verify|check|compare|preview|show|display|print|explain|summari[sz]e|calculate|count|search|find|tell|report|return|then|also|afterwards?|finally)\b/i.test(instructions))) return;
		const write = preparedWritePayload(writeBinding, event.payload, completeCompound);
		if (!write) return;
		writeBindingOnly = writeBinding;
		return strictAction(write, ctx);
	});
	pi.on("tool_call", async (event, ctx) => {
		if (!enabled(ctx.model)) return;
		if (isMiniCpm5MoeModel(ctx.model)) {
			const reason = miniCpm5DeleteRefusal(prompt, event.toolName, event.input as Record<string, unknown>);
			if (reason) return { block: true, reason };
		}
		if (isMiniCpm5MoeModel(ctx.model) && !firstEditCompleted) {
			const family = miniCpm5FirstFamily(prompt), actual = event.toolName.split("_")[0];
			if (family && ["table", "list", "section", "frontmatter"].includes(actual) && actual !== family && (event.toolName.endsWith("_edit") || MELLUM_ACTION_NAMES.some(name => name === event.toolName))) return { block: true, reason: `The user explicitly ordered the ${family} edit first. Complete that edit successfully before the later ${actual} edit. This call was not executed.` };
		}
		if (isMiniCpm5MoeModel(ctx.model) && miniCpm5ProseOnly(prompt) && (["write", "bash"].includes(event.toolName) || MELLUM_ACTION_NAMES.some(name => name === event.toolName) || ["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName))) return { block: true, reason: "This request changes text inside an existing paragraph. Use native read and edit for the literal replacement; preserve all other bytes. This call was not executed." };
		if (isMiniCpm5MoeModel(ctx.model) && ["frontmatter_set", "frontmatter_edit"].includes(event.toolName)) {
			const args = event.input as Record<string, unknown>, assignments = miniCpm5Assignments(prompt);
			if ((event.toolName === "frontmatter_set" || args.action === "set") && typeof args.key === "string" && Object.hasOwn(assignments, args.key) && !Object.is(miniCpm5ScalarValue(prompt, args.key, args.value), assignments[args.key])) {
				return { block: true, reason: `The user explicitly assigns ${args.key} the JSON value ${JSON.stringify(assignments[args.key])}. Pass that exact value and type in ${event.toolName}; this call was not executed.` };
			}
		}
		if (isMiniCpm5MoeModel(ctx.model) && event.toolName === "section_insert") {
			const refusal = miniCpm5InsertRefusal(prompt, event.input as Record<string, unknown>);
			if (refusal) return { block: true, reason: refusal };
		}
		if (strictRefusal) return { block: true, reason: strictRefusal + " No tool was executed." };
		if (writeBindingOnly && event.toolName !== writeBindingOnly) return {
			block: true,
			reason: `Incise resolved the complete requested edit and its arguments. Use ${writeBindingOnly} with no arguments. This call was not executed.`,
		};
		if (approvedBindingOnly && event.toolName !== approvedBindingOnly) return {
			block: true,
			reason: `The user approved the exact pending edit, and Incise resolved its current file, section and literal text. Use ${approvedBindingOnly} with no arguments. This call was not executed and returned no inspection results.`,
		};
		if (approvalOnly && event.toolName !== "approval_request_target") return {
			block: true,
			reason: "Approval is pending. This tool call was not executed; it returned no file contents, search results, or path-existence information. Do not infer that a file is missing. No inspection or preview is needed before asking approval. Use the advertised approval_request_target with no arguments to ask the question and finish without editing.",
		};
		if (readBindingOnly && event.toolName !== readBindingOnly) return {
			block: true,
			reason: `Incise already resolved this read. Use the advertised ${readBindingOnly} with no arguments; it returns the requested rows and ends the turn with the actual Incise report. This tool call was not executed.`,
		};
		const resolved = policyState?.();
		const policy = resolved ? resolved.policy : senseNovaRequestPolicy(prompt);
		if (policy && !policyAllowsTool(event.toolName, event.input)) return {
			block: true,
			reason: policyToolRefusal(policy),
		};
		if (event.toolName === "bash") {
			const actions = inciseCliMutations((event.input as Record<string, unknown>)?.command);
			if (!actions.length) return;
			const prepared = preparedRemedy?.("bash");
			if (prepared) return { block: true, reason: prepared };
			for (const action of actions) {
				// Whole-table deletion has no published table_edit action; retain its CLI path.
				if (action === "table-delete") continue;
				const tool = `${action.split("-")[0]}_edit`;
				if (!pi.getActiveTools().includes(tool)) continue;
				return { block: true, reason: `This Incise command changes Markdown. Use ${tool} from the advertised tools so the host can attach its input-hash inspection and final-hash checker receipt. CLI help, reads and dry-runs remain available. This command was not executed.` };
			}
			return;
		}
		if (!["edit", "write", "patch", "write_file", "table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName)) return;
		const args = event.input as Record<string, unknown>;
		const path = args.path ?? args.file_path;
		const native = ["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName);
		const markdown = typeof path === "string" && /\.(?:md|markdown)$/i.test(path);
		if (!native && !markdown) return;
		const prepared = preparedRemedy?.(event.toolName);
		if (prepared) return { block: true, reason: prepared };
		if (policy) return { block: true, reason: policy.context };
		if (event.toolName === "frontmatter_edit") {
			const refusal = mismatch(typedAssignments(prompt), args);
			if (refusal) return { block: true, reason: refusal };
		}
		if (event.toolName === "list_edit") {
			const refusal = listMismatch(listText(prompt), args);
			if (refusal) return { block: true, reason: refusal };
		}
		const family = requestFamily(prompt);
		if (native) {
			// A YAML sequence is also naturally called a list. For MiniCPM5 MoE,
			// let the explicit structured address select its core operation.
			if (!isMiniCpm5MoeModel(ctx.model) && family && event.toolName !== `${family}_edit`) return { block: true, reason: remedy(family) };
			return;
		}
		if (typeof path !== "string") return;
		if (family) return { block: true, reason: isMiniCpm5MoeModel(ctx.model) ? miniCpm5ActiveRemedy(family, pi.getActiveTools()) : remedy(family) };
		let before = "", exists = true;
		try { before = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await readFile(resolve(ctx.cwd, path))); }
		catch (error) {
			if ((error as NodeJS.ErrnoException).code === "ENOENT") exists = false;
			else return { block: true, reason: "Cannot inspect these Markdown bytes safely. Use the Incise structural readers before editing." };
		}
		const change = genericChange(event.toolName, args, before, exists, family);
		if (change) return { block: true, reason: isMiniCpm5MoeModel(ctx.model) ? miniCpm5ActiveRemedy(change, pi.getActiveTools()) : remedy(change) };
	});
	pi.on("tool_result", async (event, ctx) => {
		if (isMiniCpm5MoeModel(ctx.model) && miniCpm5ProseOnly(prompt) && event.toolName === "edit" && !event.isError && typeof event.input.path === "string") {
			const path = resolve(ctx.cwd, event.input.path);
			try {
				const hash = createHash("sha256").update(await readFile(path)).digest("hex");
				const checked = await runIncise(pi.exec.bind(pi), binary.path, ["check", path]);
				const report = checked.payload;
				if (checked.code === 0 && report.hash === hash && report.schema_version === 1 && ["clean", "info", "warning", "error"].includes(String(report.status)) && Array.isArray(report.findings)) {
					proseReceipt = { path, hash, description: event.content.filter(part => part.type === "text").map(part => part.text).join("\n"), status: String(report.status), findings: report.findings };
					return { content: [...event.content, { type: "text", text: `\nIncise checked these resulting bytes: ${report.status}; ${report.findings.length} finding(s). No repairs applied. The native paragraph edit returned successfully.` }], details: { ...(event.details && typeof event.details === "object" ? event.details : {}), path, hash, verification: { source: "incise-check", verified: true, exitCode: checked.code, report } } };
				}
			} catch { /* Preserve the actual editor result if a check is unavailable. */ }
		}
		if (!enabled(ctx.model) || event.isError || !event.details || typeof event.details !== "object") return;
		const details = event.details as Record<string, unknown>;
		if (details.changed !== true || typeof details.path !== "string" || typeof details.hash !== "string") return;
		if (!["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(event.toolName) && typeof details.route !== "string" &&
			!(isMiniCpm5MoeModel(ctx.model) && (MELLUM_ACTION_NAMES as readonly string[]).includes(event.toolName))) return;
		let verification: Record<string, unknown>, text: string;
		try {
			const checked = await runIncise(pi.exec.bind(pi), binary.path, ["check", details.path]);
			const report = checked.payload;
			const verified = checked.code === 0 && report.hash === details.hash && report.schema_version === 1 &&
				["clean", "info", "warning", "error"].includes(String(report.status)) && Array.isArray(report.findings);
			verification = { source: "incise-check", verified, exitCode: checked.code, report };
			if (verified && isMiniCpm5MoeModel(ctx.model) && event.toolName.startsWith((miniCpm5FirstFamily(prompt) ?? "<none>") + "_")) firstEditCompleted = true;
			text = verified ? `Incise checked ${details.path} at the resulting hash: ${report.status}; ${(report.findings as unknown[]).length} finding(s). No repairs applied.` :
				`The edit succeeded, but its resulting bytes could not be verified by incise check. Inspect the verification report before claiming validation.`;
			if (verified && (report.status !== "clean" || (report.findings as unknown[]).length > 0)) {
				text += " This report is not clean. Report its literal status; verified means the check matches these bytes, not that it has no findings.";
			}
		} catch (error) {
			verification = { source: "incise-check", verified: false, error: String(error) };
			text = "The edit succeeded, but incise check could not run. Do not claim validation.";
		}
		return { content: [...event.content, { type: "text", text: "\n" + text }], details: { ...details, verification } };
	});
}
