import { withFileMutationQueue, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import type { TSchema } from "typebox";

import { packageVersion, resolveBinary, type ResolvedBinary } from "./binary.ts";
import { installCheckSkillTool } from "./check-skill.ts";
import { installMiniCpmListProfile, MINICPM_LIST_TOOL_NAMES } from "./minicpm-list.ts";
import { installPlanProfile, PLAN_TOOL_NAME } from "./plan-profile.ts";
import { CONSENSUS_TOOL_NAME, installConsensusProfile } from "./consensus-profile.ts";
import { prepareInvocation, READ_SUBCOMMAND, type ToolArguments } from "./normalize.ts";
import {
	requestedProfile,
	modelFamily,
	isMiniCpm5MoeModel,
	selectProfile,
	type ProfileDecision,
	type RequestedProfile,
} from "./profiles.ts";
import { binaryVersion, processError, runIncise } from "./runner.ts";
import { senseNovaRequestPolicy } from "./request-policy.ts";
import { installSenseNovaWorkflow } from "./sensenova-workflow.ts";
import { installMellumWorkflow, MELLUM_COMPLETION } from "./mellum-workflow.ts";
import { MellumIntentClarification } from "./mellum-intent-veto.ts";
import { MellumGrounding } from "./mellum-grounding.ts";
import { mellumItemPayloadRemedy } from "./mellum-arguments.ts";
import { mellumConditionalAppend } from "./mellum-conditions.ts";
import { ownedListInsertion } from "./mellum-owned-text.ts";
import { mellumCanFinish, mellumNeedsContinuation } from "./mellum-completion.ts";
import { mellumActionTools, type MellumActionTool } from "./mellum-tools.ts";
import { miniCpm5Arguments, miniCpm5ActionNames, miniCpm5RoutingPrompt, miniCpm5TypedValue, miniCpm5StructuralOnly, miniCpm5ProseOnly, miniCpm5ReadCompletion } from "./minicpm5-arguments.ts";
import { miniCpm5AppendCheckbox } from "./minicpm5-compound.ts";
import { miniCpm5ApprovedAppendPrompt } from "./approved-followup.ts";
import { typedLiteral, mellumCoreOperation } from "./mellum-typed.ts";
import { compoundLiteral } from "./mellum-literal-plan.ts";
import { ownedCellPair } from "./mellum-owned-cells.ts";
import { inspectBeforeEdit, type Inspection } from "./workflow-inspection.ts";
import { installSafeRoutedProfile, ordinalTableReadIntent, type SafeRouteKind } from "./safe-routed.ts";
import { loadMeasuredSchemas, PROMPT_METADATA, STRUCTURAL_READ_SCHEMAS, type ToolSchema } from "./schemas.ts";

interface Diagnostics {
	packageVersion: string;
	binary?: ResolvedBinary;
	binaryVersion?: string;
	schemas: ToolSchema[];
	error?: string;
	fatalMismatch: boolean;
	registeredTools?: string[];
	schemasAvailable?: boolean;
	requestedProfile?: RequestedProfile;
	profileDecision?: ProfileDecision;
	activeRoute?: SafeRouteKind | "standard";
}

function diagnosticText(diagnostics: Diagnostics): string {
	const schemasAvailable = diagnostics.schemasAvailable ?? diagnostics.schemas.length > 0;
	const registered = diagnostics.registeredTools && !diagnostics.fatalMismatch
		? diagnostics.registeredTools.join(", ")
		: diagnostics.schemas.length > 0 && !diagnostics.fatalMismatch
		? [...diagnostics.schemas, ...STRUCTURAL_READ_SCHEMAS].map((schema) => schema.name).join(", ")
		: "none";
	const lines = [
		`pi-incise ${diagnostics.packageVersion}`,
		`binary: ${diagnostics.binary?.path ?? "not found"}`,
		`binary source: ${diagnostics.binary?.source ?? "none"}`,
		`binary version: ${diagnostics.binaryVersion ?? "unknown"}`,
		`schemas: ${schemasAvailable ? "available" : "unavailable"}`,
		`registered tools: ${registered}`,
	];
	if (diagnostics.requestedProfile) {
		lines.push(`profile requested: ${diagnostics.requestedProfile}`);
		lines.push(`profile effective: ${diagnostics.profileDecision?.effective ?? "pending first model-bearing turn"}`);
	}
	if (diagnostics.profileDecision) {
		lines.push(`model: ${diagnostics.profileDecision.model}`);
		lines.push(`model family: ${diagnostics.profileDecision.family}`);
		lines.push(`profile reason: ${diagnostics.profileDecision.reason}`);
	}
	if (diagnostics.activeRoute) lines.push(`last route: ${diagnostics.activeRoute}`);
	if (diagnostics.binaryVersion && diagnostics.binaryVersion !== diagnostics.packageVersion) {
		lines.push(`warning: package ${diagnostics.packageVersion} is using incise ${diagnostics.binaryVersion}`);
	}
	if (diagnostics.error) lines.push(`error: ${diagnostics.error}`);
	return lines.join("\n");
}

function registerDoctor(pi: ExtensionAPI, diagnostics: Diagnostics): void {
	pi.registerCommand("incise-doctor", {
		description: "Report the pi-incise package, binary, schema, and tool status",
		handler: async (_args, ctx) => {
			const text = diagnosticText(diagnostics);
			const severity = diagnostics.error || diagnostics.fatalMismatch ? "error" :
				diagnostics.binaryVersion && diagnostics.binaryVersion !== diagnostics.packageVersion ? "warning" : "info";
			ctx.ui.notify(text, severity);
		},
	});
}

function argvFor(name: string, operation: string, path: string, args: ToolArguments): string[] {
	const argv = [operation, path];
	if (!(name in READ_SUBCOMMAND) || ["table_get", "list_get", "frontmatter_get"].includes(name)) {
		argv.push("--args", JSON.stringify(args));
	}
	return argv;
}

function registerTool(pi: ExtensionAPI, binary: ResolvedBinary, schema: ToolSchema, workflow: boolean,
	mellumEnabled: (ctx: { model?: { id?: string } }) => boolean, binding?: MellumActionTool, grounding?: MellumGrounding, requestPrompt?: () => string, sequential = false): void {
	const prompt = PROMPT_METADATA[schema.name];
	pi.registerTool({
		name: schema.name,
		...(sequential ? { executionMode: "sequential" as const } : {}),
		label: schema.name,
		description: schema.description,
		promptSnippet: prompt?.snippet,
		promptGuidelines: prompt?.guidelines,
		parameters: schema.parameters as TSchema,
		async execute(_toolCallId, params, signal, _onUpdate, ctx) {
			const miniCpm5 = workflow && isMiniCpm5MoeModel(ctx.model);
			if (binding && !mellumEnabled(ctx) && !miniCpm5) throw new Error("This action tool requires the explicit Mellum safe-routed profile.");
			if (binding && !pi.getActiveTools().includes(schema.name)) throw new Error("This action tool is not active for the current request. Use the advertised Incise tools.");
			const arguments_ = miniCpm5 ? miniCpm5Arguments(schema.name, params as ToolArguments, requestPrompt?.()) : params as ToolArguments;
			const prepared = prepareInvocation(binding?.baseName ?? schema.name,
				binding ? { ...arguments_, action: binding.action } : arguments_, ctx.cwd);
			const invocation = { ...prepared, operation: mellumCoreOperation(prepared.operation, mellumEnabled(ctx) || miniCpm5 && miniCpm5TypedValue(prepared.args.value)) };
			if (mellumEnabled(ctx) && invocation.operation === "list-add-item") {
				const refusal = mellumItemPayloadRemedy(invocation.args);
				if (refusal) throw new Error(refusal);
			}
			let inspection: Inspection | undefined;
			const call = async () => {
				const argv = argvFor(schema.name, invocation.operation, invocation.path, invocation.args);
				if (invocation.write && (mellumEnabled(ctx) || (workflow && (isMiniCpm5MoeModel(ctx.model) ||
					ctx.model?.id === "sensenova-loop-9b-q8" && pi.getActiveTools().some(name => ["bash", "edit", "write"].includes(name)))))) {
					inspection = await inspectBeforeEdit(pi.exec.bind(pi), binary.path, invocation.operation, invocation.path, invocation.args, signal,
						mellumEnabled(ctx) && grounding ? (reader,payload) => grounding.reader(reader,payload,pi.exec.bind(pi),binary.path,signal,invocation.args) : undefined);
					if (mellumEnabled(ctx)) grounding?.guard(schema.name,invocation.path,inspection.hash,invocation.operation,invocation.args);
					argv.push("--if-match", inspection.hash);
				}
				return runIncise(pi.exec.bind(pi), binary.path, argv, signal);
			};
			let result;
			try {
				result = invocation.write ? await withFileMutationQueue(invocation.path, call) : await call();
			} catch (error) {
				if (!(error instanceof MellumIntentClarification) || !mellumEnabled(ctx) || !inspection) throw error;
				return {
					content: [{type:"text",text:error.question()}],
					details: {changed:false,validated:true,mutationExecuted:false,route:"intent-clarification",
						kind:error.kind,target:error.target,path:invocation.path,hash:inspection.hash,inspection},
					terminate:true,
				};
			}
			if (result.code !== 0 || result.payload.ok === false) throw processError(result);

			if (invocation.write) {
				if (mellumEnabled(ctx) && typeof result.payload.hash === "string") grounding?.changed(invocation.path,result.payload.hash);
				return {
					content: [{ type: "text", text: String(result.payload.description ?? "") + (inspection ? `\nIncise inspected ${inspection.readers.join(" and ")} at the edit input hash.` : "") }],
					details: {
						exitCode: result.code,
						hash: result.payload.hash,
						path: result.payload.path ?? invocation.path,
						changed: Boolean(result.payload.changed),
						...(miniCpm5 ? { resolvedArguments: invocation.args } : {}),
						...(inspection ? { inspection: { ...inspection, guarded: true } } : {}),
					},
				};
			}
			const view = mellumEnabled(ctx) && grounding ? await grounding.reader(schema.name,result.payload,pi.exec.bind(pi),binary.path,signal,invocation.args) : result.payload;
			return {
				content: [{ type: "text", text: String(view.text ?? "") }],
				details: {
					exitCode: result.code,
					hash: result.payload.hash,
					path: result.payload.path ?? invocation.path,
					rows: result.payload.rows,
					list: result.payload.list,
					frontmatter: result.payload.frontmatter,
					...(view.grounding ? { grounding: view.grounding } : {}),
				},
			};
		},
	});
}

export default async function inciseExtension(pi: ExtensionAPI): Promise<void> {
	const expectedVersion = packageVersion();
	const binary = resolveBinary();
	const diagnostics: Diagnostics = {
		packageVersion: expectedVersion,
		binary,
		schemas: [],
		fatalMismatch: false,
	};
	let profile: RequestedProfile;
	try {
		profile = requestedProfile(process.env.INCISE_PROFILE);
		diagnostics.requestedProfile = profile;
	} catch (error) {
		diagnostics.error = error instanceof Error ? error.message : String(error);
		registerDoctor(pi, diagnostics);
		return;
	}

	if (!binary) {
		diagnostics.error = "No Incise binary is available for this platform. Set INCISE_BIN or install incise on PATH.";
		registerDoctor(pi, diagnostics);
		return;
	}

	diagnostics.binaryVersion = await binaryVersion(pi.exec.bind(pi), binary.path);
	if (binary.source === "package" && diagnostics.binaryVersion !== expectedVersion) {
		diagnostics.fatalMismatch = true;
		diagnostics.error = "The packaged native binary version does not match pi-incise; reinstall the package.";
		registerDoctor(pi, diagnostics);
		return;
	}
	if (profile === "minicpm-list") {
		diagnostics.profileDecision = selectProfile(profile, undefined);
		diagnostics.schemasAvailable = true;
		diagnostics.registeredTools = [...MINICPM_LIST_TOOL_NAMES];
		registerDoctor(pi, diagnostics);
		installMiniCpmListProfile(pi, binary);
		return;
	}
	if (profile === "plan") {
		// Experimental: one grounded edit-plan tool; never selected by auto.
		diagnostics.profileDecision = selectProfile(profile, undefined);
		diagnostics.schemasAvailable = true;
		diagnostics.registeredTools = [PLAN_TOOL_NAME];
		registerDoctor(pi, diagnostics);
		installPlanProfile(pi, binary, { terminate: process.env.INCISE_PLAN_TERMINATE !== "0", review: process.env.INCISE_PLAN_REVIEW === "1" });
		return;
	}
	if (profile === "consensus") {
		// Experimental: two independent methods must agree before an automatic save; never selected by auto.
		diagnostics.profileDecision = selectProfile(profile, undefined);
		try {
			diagnostics.schemas = await loadMeasuredSchemas(pi.exec.bind(pi), binary.path, "measured");
		} catch (error) {
			diagnostics.error = error instanceof Error ? error.message : String(error);
			registerDoctor(pi, diagnostics);
			return;
		}
		diagnostics.schemasAvailable = true;
		diagnostics.registeredTools = [CONSENSUS_TOOL_NAME];
		registerDoctor(pi, diagnostics);
		installConsensusProfile(pi, binary, { schemas: diagnostics.schemas, terminate: process.env.INCISE_PLAN_TERMINATE !== "0" });
		return;
	}

	try {
		diagnostics.schemas = await loadMeasuredSchemas(
			pi.exec.bind(pi),
			binary.path,
			profile === "safe-small" ? "safe-small" : "measured",
		);
	} catch (error) {
		diagnostics.error = error instanceof Error ? error.message : String(error);
		registerDoctor(pi, diagnostics);
		return;
	}

	const structural = profile === "safe-small" ? [] : STRUCTURAL_READ_SCHEMAS;
	const senseNovaWorkflow = profile === "safe-routed" || (profile === "auto" &&
		(!process.env.INCISE_MODEL_FAMILY || process.env.INCISE_MODEL_FAMILY.toLowerCase() === "sensenova"));
	let routeControl: ReturnType<typeof installSafeRoutedProfile> | undefined;
	const mellumModel = (ctx: { model?: { id?: string } }) => profile === "safe-routed" && ctx.model?.id === "mellum21-instruct-q8";
	const mellumGrounding = profile === "safe-routed" ? new MellumGrounding(diagnostics.schemas) : undefined;
	if (profile === "safe-routed") installMellumWorkflow(pi, binary, mellumModel,
		() => routeControl?.requestPolicyState(), name => routeControl?.markdownMutationRemedy(name),
		() => routeControl?.preparedWriteBinding(),mellumGrounding);
	if (senseNovaWorkflow) installSenseNovaWorkflow(pi, binary,
		name => routeControl?.markdownMutationRemedy(name), () => routeControl?.requestPolicyState(),
		() => routeControl?.preparedReadBinding(), () => routeControl?.approvedFollowupBinding(),
		() => routeControl?.preparedWriteBinding());
	const schemas = [...diagnostics.schemas, ...structural];
	let currentRequestPrompt = "";
	let miniSequential = false;
	pi.on("before_agent_start", (event, ctx) => {
		currentRequestPrompt = "prompt" in event ? event.prompt : "";
		const sequential = senseNovaWorkflow && isMiniCpm5MoeModel(ctx.model);
		if (sequential === miniSequential) return;
		miniSequential = sequential;
		// Pi preflights parallel siblings before any can complete. Serialize this
		// model's structural actions so explicit order guards see actual receipts.
		// Restore original definitions when switching to a different identity.
		const active = pi.getActiveTools();
		for (const schema of schemas.filter(schema => ["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(schema.name))) {
			registerTool(pi,binary,schema,senseNovaWorkflow,mellumModel,undefined,mellumGrounding,() => currentRequestPrompt,sequential);
		}
		for (const tool of mellumTools) registerTool(pi,binary,tool.schema,senseNovaWorkflow,mellumModel,tool,mellumGrounding,() => currentRequestPrompt,sequential);
		pi.setActiveTools(active);
	});
	const mellumTools = profile === "safe-routed" || profile === "auto" ? mellumActionTools(diagnostics.schemas) : [];
	const mellumReaders = profile === "safe-routed" ? (await loadMeasuredSchemas(pi.exec.bind(pi),binary.path,"safe-small"))
		.filter(schema => schema.name === "list_get") : [];
	diagnostics.registeredTools = [...schemas.map((schema) => schema.name), ...mellumTools.map(tool => tool.schema.name),...mellumReaders.map(schema => schema.name)];
	for (const schema of schemas) {
		registerTool(pi, binary, schema, senseNovaWorkflow, mellumModel,undefined,mellumGrounding, () => currentRequestPrompt);
	}

	for (const tool of mellumTools) registerTool(pi, binary, tool.schema, senseNovaWorkflow, mellumModel, tool,mellumGrounding, () => currentRequestPrompt);
	for (const schema of mellumReaders) registerTool(pi,binary,schema,false,mellumModel,undefined,mellumGrounding);

	if (profile !== "auto") diagnostics.profileDecision = selectProfile(profile, undefined);
	if (profile === "auto" || profile === "safe-routed") {
		let decision = diagnostics.profileDecision;
		const familyOverride = profile === "auto" ? process.env.INCISE_MODEL_FAMILY : undefined;
		const senseNovaModel = (ctx: { model?: { id?: string } }) => senseNovaWorkflow && ctx.model?.id === "sensenova-loop-9b-q8";
		if (profile === "auto" && familyOverride) {
			try {
				decision = selectProfile(profile, undefined, familyOverride);
				diagnostics.profileDecision = decision;
			} catch (error) {
				diagnostics.error = error instanceof Error ? error.message : String(error);
			}
		}
		if (diagnostics.error) {
			registerDoctor(pi, diagnostics);
			return;
		}
		routeControl = installSafeRoutedProfile(pi, binary, {
			standardTools: schemas.map((schema) => schema.name),
			additionalOwnedTools: [...mellumTools.map(tool => tool.schema.name),...mellumReaders.map(schema => schema.name)],
			preserveForeignRead(ctx) { return isMiniCpm5MoeModel(ctx.model); },
			normalizePrompt(ctx, prompt) { return isMiniCpm5MoeModel(ctx.model) ? miniCpm5RoutingPrompt(prompt) : undefined; },
			approvedFollowupPrompt(ctx, prompt, branch) { return isMiniCpm5MoeModel(ctx.model) ? miniCpm5ApprovedAppendPrompt(prompt, branch) : undefined; },
			refreshFallbackPrompt(ctx) { return isMiniCpm5MoeModel(ctx.model); },
			restrictStructuralWrites(ctx, prompt) {
				return isMiniCpm5MoeModel(ctx.model) && miniCpm5StructuralOnly(prompt);
			},
			suppressForeignTools(ctx, prompt) { return isMiniCpm5MoeModel(ctx.model) && miniCpm5ProseOnly(prompt) ? ["write", "bash"] : []; },
			prepareLiteralRequests(ctx) { return mellumModel(ctx) || isMiniCpm5MoeModel(ctx.model); },
			preserveFrontmatterTypes(ctx) { return mellumModel(ctx) || (isMiniCpm5MoeModel(ctx.model) ? miniCpm5TypedValue : false); },
			fallbackTools(ctx, prompt) {
				if (isMiniCpm5MoeModel(ctx.model) && miniCpm5ProseOnly(prompt)) return [];
				if (isMiniCpm5MoeModel(ctx.model)) return [...schemas.filter(schema => !schema.name.endsWith("_edit")).map(schema => schema.name), ...miniCpm5ActionNames(prompt, mellumTools.map(tool => tool.schema.name))];
				if (!mellumModel(ctx)) return;
				const fallback = [...schemas.filter(schema => !schema.name.endsWith("_edit")).map(schema => schema.name),
					...mellumReaders.map(schema => schema.name),...mellumTools.map(tool => tool.schema.name)];
				if (mellumNeedsContinuation(prompt)) return fallback;
				if (typedLiteral(prompt)) {
					return [...schemas.filter(schema => !schema.name.endsWith("_edit")).map(schema => schema.name), "frontmatter_set"];
				}
				const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
				if (/\b(?:create|add|insert)\b[^\n]*\b(?:child\s+(?:section|heading)|subsection)\b/i.test(instructions)) {
					return [...schemas.filter(schema => !schema.name.endsWith("_edit")).map(schema => schema.name), "section_insert"];
				}
				return fallback;
			},
			canPrepare(ctx, prompt) {
				if (isMiniCpm5MoeModel(ctx.model)) return !mellumNeedsContinuation(prompt) || miniCpm5AppendCheckbox(prompt) !== undefined || ordinalTableReadIntent(miniCpm5RoutingPrompt(prompt)) !== undefined || compoundLiteral(prompt) !== undefined || ownedCellPair(prompt) !== undefined || mellumConditionalAppend(prompt) !== undefined || ownedListInsertion(prompt) !== undefined;
				return !mellumModel(ctx) || !mellumNeedsContinuation(prompt) || compoundLiteral(prompt) !== undefined || ownedCellPair(prompt) !== undefined || mellumConditionalAppend(prompt) !== undefined || ownedListInsertion(prompt) !== undefined;
			},
			prepareExplicitSubtreeDelete(ctx) { return mellumModel(ctx) || isMiniCpm5MoeModel(ctx.model); },
			prepareWholeTableRead(ctx) { return senseNovaModel(ctx) || mellumModel(ctx) || isMiniCpm5MoeModel(ctx.model); },
			prepareReleaseSections(ctx) { return isMiniCpm5MoeModel(ctx.model); },
			prepareContextualTable(ctx) { return senseNovaModel(ctx) && process.env.INCISE_SENSENOVA_TOOL_ONLY === "1"; },
			nativeCompletion(ctx, kind, prompt, schema) {
				if (mellumModel(ctx)) return mellumCanFinish(kind, prompt, schema);
				if (isMiniCpm5MoeModel(ctx.model)) {
					if (kind === "literal-compound" && miniCpm5AppendCheckbox(prompt)) return true;
					if (kind === "table-query" && miniCpm5ReadCompletion(schema, mellumNeedsContinuation(prompt) && !ordinalTableReadIntent(miniCpm5RoutingPrompt(prompt)), prompt)) return true;
					return mellumCanFinish(kind, prompt, schema);
				}
				if (!senseNovaModel(ctx)) return false;
				if (kind === "condition-result" || kind === "approval-request") return true;
				const instructions = prompt.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ");
				if (kind === "table-query") return !/\b(?:first\s+(?:read|inspect|show|list)|afterwards?|finally|explain|summari[sz]e|why|then\s+(?:edit|write|change|add|remove|delete|update|read|inspect|verify|check|explain|summari[sz]e))\b/i.test(instructions);
				if (kind === "list-inspection") return !/\b(?:then|afterwards?|finally|explain|summari[sz]e|why)\b/i.test(instructions);
				return !/\b(?:then|afterwards?|finally|verify|inspect|read|explain|summari[sz]e|check)\b/i.test(instructions);
			},
			useOperationDelta(ctx) {
				return senseNovaModel(ctx);
			},
			requestPolicy(ctx, prompt) {
				return senseNovaModel(ctx) || mellumModel(ctx) || isMiniCpm5MoeModel(ctx.model) ? senseNovaRequestPolicy(prompt, mellumModel(ctx)) : undefined;
			},
			useStructuredPrompt(ctx) {
				return modelFamily(ctx.model, familyOverride) === "inkling" || mellumModel(ctx) ||
					senseNovaModel(ctx) || isMiniCpm5MoeModel(ctx.model);
			},
			completionPrompt(ctx) {
				if (mellumModel(ctx)) return MELLUM_COMPLETION;
				if (!senseNovaModel(ctx) && !isMiniCpm5MoeModel(ctx.model)) return undefined;
				return "The bound Incise operation has completed successfully. " +
					"Report the completed change or requested read result. " +
					"Do not repeat the completed operation or invent additional work. " +
					"Follow any remaining user-requested steps using only tools that are currently available.";
			},
			boundListReadback(ctx, kind, prompt) {
				return senseNovaModel(ctx) && kind === "list-append-target" &&
					!/\b(?:read|inspect|show|display|preview|verify|check|examine|look|print|contents|if|unless|when|whether|until|provided|confirm|confirmation|approval|permission|ask|wait)\b/i.test(prompt);
			},
			isEnabled(ctx) {
				if (!decision && ctx.model) {
					decision = selectProfile(profile, ctx.model, familyOverride);
					diagnostics.profileDecision = decision;
				}
				return decision?.effective === "safe-routed";
			},
			onRoute(route) { diagnostics.activeRoute = route; },
		});
	}
	installCheckSkillTool(pi, binary, schemas.map((schema) => schema.name));
	registerDoctor(pi, diagnostics);
}
