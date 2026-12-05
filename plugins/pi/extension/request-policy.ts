import { clarifyingRename } from "./literal-requests.ts";

export interface PreparedRequestPolicy {
	mode: "read-only" | "conditional";
	headingCondition?: { heading: string; prepareWhenPresent: boolean };
	context: string;
	inspectionComplete?: boolean;
	approvalRequired?: boolean;
	sectionClarification?: string;
	listInspection?: { heading: string; loose: boolean; exactlyOnce?: string };
}

/** The native refusal returns no file or shell result and certifies no execution. */
export function policyToolRefusal(policy: PreparedRequestPolicy): string {
	return policy.context + " Only read-only inspection is permitted while this policy is active. " +
		"Use read, grep, find or the Incise readers; opaque shell/program execution and file changes are blocked. This call was not executed.";
}

/** Narrow inspection capabilities while user-required permission is withheld. */
export function policyAllowsTool(toolName: string, input: unknown): boolean {
	if (["read", "grep", "find", "ls", "table_get", "table_query", "frontmatter_get", "list_get", "section_get",
		"md_tables", "md_lists", "md_outline", "md_check",
		"approval_request_target", "condition_result_target", "section_clarification_target", "list_inspection_target", "list_readback_target"].includes(toolName)) return true;
	if (toolName !== "bash" || !input || typeof input !== "object" || Array.isArray(input)) return false;
	const arguments_ = input as Record<string, unknown>;
	if (Object.keys(arguments_).some(key => !["command", "timeout"].includes(key))) return false;
	const command = arguments_.command;
	// This is deliberately not a general shell parser. Other inspections have
	// native read tools; opaque shell/program execution cannot prove no writes.
	return typeof command === "string" && /^(?:pwd(?:[ \t]+-[LP])?|ls(?:[ \t]+(?:[A-Za-z0-9_./-]+|"[A-Za-z0-9_./ -]+"|'[A-Za-z0-9_./ -]+'))*)$/.test(command.trim());
}

/** Preserve prerequisites outside quoted item/heading/code data before preparing an edit. */
export function senseNovaRequestPolicy(prompt: string, mellumPolicies = false): PreparedRequestPolicy | undefined {
	const instructions = prompt
		.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, (text) => " ".repeat(text.length))
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, (text) => " ".repeat(text.length))
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, (text) => " ".repeat(text.length));
	const listTarget = /\b(loose|tight)\s+list\s+under\s+["“]([^"”\n]+)["”]/i.exec(prompt);
	const listInspection = listTarget && /[a-z]/i.test(instructions[listTarget.index])
		? { heading: listTarget[2], loose: listTarget[1].toLowerCase() === "loose" } : undefined;
	const permission = (mellumPolicies ? instructions.replace(/\bask\s+for\s+my\s+(approval|confirmation)\b/gi, "ask for $1") : instructions)
		.replace(/\b(?:do\s+not|don't|never)\s+(?:ask|wait)\b[^.!?\n]*/gi, " ")
		.replace(/\b(?:no\s+need|you\s+(?:do\s+not|don't)\s+need|you\s+need\s+not)\s+to\s+(?:ask|wait)\b[^.!?\n]*/gi, " ");
	const approval = /\bask(?:\s+me)?\s+(?:for\s+)?(?:approval|confirmation)\b/i.test(permission) ||
		/\b(?:confirm|check)\s+with\s+me\s+before\b/i.test(permission) ||
		/\bwait\s+(?:until|for)\b[^.!?\n]{0,80}\b(?:approve|approval|confirm|confirmation)\b/i.test(permission) ||
		/\b(?:do\s+not|don't|must\s+not)\s+(?:edit|change|add|insert|remove|delete|modify)\b[^.!?\n]{0,100}\buntil\b[^.!?\n]{0,60}\b(?:approve|confirm)\b/i.test(permission);
	if (approval) return {
		approvalRequired: true,
		mode: "read-only",
		context: "The user requires approval or confirmation before changes. " +
			"Ask only whether to proceed with the requested edit, then wait. " +
			"Incise mutation tools are withheld for this request.",
	};
	const clarification = mellumPolicies ? clarifyingRename(prompt) : undefined;
	if (/\b(?:ask(?:\s+me)?\s+(?:which|to\s+clarify)|do\s+not\s+guess|don't\s+guess)\b/i.test(instructions)) return {
		mode: "read-only",
		...(clarification ? { sectionClarification: clarification.section } : {}),
		context: "The user requires clarification rather than guessing a target. Ask the requested clarification and wait. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	const leaveUntouched = mellumPolicies &&
		/(?:^|[.!?;])\s*leave\s+(?:the\s+|this\s+)?(?:file|note|document)\s+(?:alone|untouched|unchanged)\s*(?:[.!?;]|$)/i.test(instructions) &&
		!/\b(?:if|unless|until|provided|assuming|except|only\s+when)\b/i.test(instructions);
	if (leaveUntouched || /\b(?:do\s+not|don't|must\s+not|never)\s+(?:edit|modify|change|alter)\s+(?:the\s+file|(?:(?:any|the|these|all)\s+)?files|this\s+(?:file|document)|anything)\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+add,?\s*remove\s+or\s+change\s+anything\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+(?:edit|modify|change)\s+(?:yet|for\s+now)\b/i.test(instructions)) return {
		mode: "read-only",
		listInspection: !/\b(?:if|unless|until|provided|only\s+when)\b/i.test(instructions) &&
			/\b(?:item\s+texts|how\s+many\s+items|count\s+(?:the\s+)?items)\b/i.test(instructions) ? listInspection : undefined,
		context: "The user explicitly requested inspection without editing. Use only inspection tools and answer the requested question. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	const conditions = [...instructions.matchAll(mellumPolicies
		? /\b(?:if|unless|until|provided|assuming|only\s+when)\b/gi
		: /\b(?:if|unless|until|provided|only\s+when)\b/gi)];
	if (conditions.length) {
		// Recognize only one positive structural predicate outside quoted/code data.
		const predicate = /\b(?:only\s+proceed\s+)?if\s+(?:a|the)\s+heading\s+(?:named\s+)?["“]([^"”\n]+)["”]\s+exists(?:\s+in\s+(?:`[^`\n]+\.md`|[^\s,;`"'<>]+\.md))?\s*([,;.])/gi;
		const match = [...prompt.matchAll(predicate)].find((item) =>
			conditions.length === 1 && conditions[0].index === item.index + item[0].toLowerCase().indexOf("if"));
		const once = /\bcontains\s+exactly\s+one\s+item\s+["“]([^"”\n]+)["”]/i.exec(prompt);
		const satisfiedMembership = conditions.length === 1 && once && listInspection &&
			/\bif\s+it\s+is\s+already\s+present\s+once,\s*leave\s+the\s+file\s+unchanged\s*[.!]?$/i.test(prompt.trim());
		return {
			mode: "conditional",
			listInspection: satisfiedMembership ? { ...listInspection, exactlyOnce: once[1] } : undefined,
			headingCondition: match ? { heading: match[1], prepareWhenPresent: match[2] === "," } : undefined,
			context: "The request is conditional; file changes are blocked until its prerequisite is resolved. " +
				"Inspect only as needed. If recorded results already answer whether the condition holds, briefly " +
				"report that outcome and that no edit was performed, then stop. Otherwise report what remains " +
				"unverified. Do not invent checks or unrequested search details.",
		};
	}
	return undefined;
}
