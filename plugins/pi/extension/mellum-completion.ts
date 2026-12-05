import { ownedListInsertion } from "./mellum-owned-text.ts";
import type { SafeRouteKind } from "./safe-routed.ts";
import type { ToolSchema } from "./schemas.ts";
import { senseNovaRequestPolicy } from "./request-policy.ts";
import { conditionalAppend } from "./literal-requests.ts";
import { compoundLiteral } from "./mellum-literal-plan.ts";
import { ownedCellPair } from "./mellum-owned-cells.ts";

function instructionsOf(prompt: string): string {
	return prompt.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, " ")
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, " ")
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, " ");
}

/** A single prepared binding must not consume a request containing later steps. */
export function mellumNeedsContinuation(prompt: string): boolean {
	const instructions = instructionsOf(prompt);
	const commands = instructions.split(/(?:[.!?;]\s+|\r?\n[ \t]*\r?\n)/)
		.map(part => part.trim().replace(/^in\b[^:,\n]*[:,]\s*/i, ""))
		.filter(part => /^(?:add|append|insert|remove|delete|update|change|set|mark|rename|replace|promote|demote|clear|fill|create|make|ensure|confirm|read|inspect|verify|check|show|display|print|explain|summari[sz]e)\b/i.test(part));
	if (commands.length > 1) return true;
	return /\b(?:then|also|afterwards?|finally|both)\b/i.test(instructions) ||
		/\b(?:and|plus)\s+(?:also\s+)?(?:add|append|insert|remove|delete|update|change|set|mark|rename|replace|promote|demote|clear|fill|create|read|inspect|verify|check|show|display|print|explain|summari[sz]e|compare|count|calculate|tell|report|find|search)\b/i.test(instructions);
}

/** A model may finish a simple request through the actual guarded tool result. */
export function mellumCanFinish(kind: SafeRouteKind, prompt: string, schema?: ToolSchema): boolean {
	if (kind === "section-clarification") return senseNovaRequestPolicy(prompt, true)?.sectionClarification !== undefined;
	if (kind === "approval-request" || kind === "condition-result") {
		const policy = senseNovaRequestPolicy(prompt, true);
		const text = instructionsOf(prompt);
		if (mellumNeedsContinuation(prompt) ||
			/\b(?:read|inspect|verify|check|show|display|print|explain|summari[sz]e|compare|count|calculate|tell|find|search|why)\b/i.test(text)) return false;
		return kind === "approval-request" ? policy?.approvalRequired === true :
			(policy?.headingCondition !== undefined || policy?.mode === "conditional" && conditionalAppend(prompt)?.requiredChild !== undefined) && conditionalAppend(prompt) !== undefined;
	}
	if (["table-query", "list-inspection"].includes(kind)) return false;
	const args = schema?.parameters;
	if (!args || args.type !== "object" || !args.properties || typeof args.properties !== "object" ||
		Array.isArray(args.properties) || Object.keys(args.properties).length !== 0 || args.additionalProperties !== false ||
		(args.required !== undefined && (!Array.isArray(args.required) || args.required.length !== 0))) return false;
	if (kind === "section-append" && conditionalAppend(prompt)) return true;
	if (kind === "list-append-target" && ownedListInsertion(prompt)) return true;
	if (kind === "literal-compound") return compoundLiteral(prompt) !== undefined || ownedCellPair(prompt) !== undefined;
	const instructions = instructionsOf(prompt);
	// These requests need a model continuation after the first prepared operation.
	if (mellumNeedsContinuation(prompt) ||
		/\b(?:read|inspect|verify|check|show|display|print|explain|summari[sz]e|compare|count|calculate|tell|report|find|search)\b/i.test(instructions)) return false;
	return true;
}
