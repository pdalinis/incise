export interface PreparedRequestPolicy {
	mode: "read-only" | "conditional";
	headingCondition?: { heading: string; prepareWhenPresent: boolean };
	context: string;
	inspectionComplete?: boolean;
	approvalRequired?: boolean;
	listInspection?: { heading: string; loose: boolean; exactlyOnce?: string };
}

/** Preserve prerequisites outside quoted item/heading/code data before preparing an edit. */
export function senseNovaRequestPolicy(prompt: string): PreparedRequestPolicy | undefined {
	const instructions = prompt
		.replace(/```[\s\S]*?```|~~~[\s\S]*?~~~/g, (text) => " ".repeat(text.length))
		.replace(/`[^`\n]*`|"[^"\n]*"|“[^”\n]*”/g, (text) => " ".repeat(text.length))
		.replace(/(^|[\s([:])'[^'\n]*'(?=$|[\s)\],.!?:;])/g, (text) => " ".repeat(text.length));
	const listTarget = /\b(loose|tight)\s+list\s+under\s+["“]([^"”\n]+)["”]/i.exec(prompt);
	const listInspection = listTarget && /[a-z]/i.test(instructions[listTarget.index])
		? { heading: listTarget[2], loose: listTarget[1].toLowerCase() === "loose" } : undefined;
	const permission = instructions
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
	if (/\b(?:ask(?:\s+me)?\s+(?:which|to\s+clarify)|do\s+not\s+guess|don't\s+guess)\b/i.test(instructions)) return {
		mode: "read-only",
		context: "The user requires clarification rather than guessing a target. Ask the requested clarification and wait. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	if (/\b(?:do\s+not|don't|must\s+not|never)\s+(?:edit|modify|change|alter)\s+(?:the\s+file|(?:(?:any|the|these|all)\s+)?files|this\s+(?:file|document)|anything)\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+add,?\s*remove\s+or\s+change\s+anything\s*(?:[.!?;]|$)/i.test(instructions) ||
		/\b(?:do\s+not|don't)\s+(?:edit|modify|change)\s+(?:yet|for\s+now)\b/i.test(instructions)) return {
		mode: "read-only",
		listInspection: !/\b(?:if|unless|until|provided|only\s+when)\b/i.test(instructions) &&
			/\b(?:item\s+texts|how\s+many\s+items|count\s+(?:the\s+)?items)\b/i.test(instructions) ? listInspection : undefined,
		context: "The user explicitly requested inspection without editing. Use only inspection tools and answer the requested question. " +
			"Incise mutation tools are withheld for this request. Do not perform or claim an edit.",
	};
	const conditions = [...instructions.matchAll(/\b(?:if|unless|until|provided|only\s+when)\b/gi)];
	if (conditions.length) {
		// Recognize only one positive structural predicate outside quoted/code data.
		const predicate = /\b(?:only\s+proceed\s+)?if\s+(?:a|the)\s+heading\s+(?:named\s+)?["“]([^"”\n]+)["”]\s+exists\s*([,;.])/gi;
		const match = [...prompt.matchAll(predicate)].find((item) =>
			conditions.length === 1 && conditions[0].index === item.index + item[0].toLowerCase().indexOf("if"));
		const once = /\bcontains\s+exactly\s+one\s+item\s+["“]([^"”\n]+)["”]/i.exec(prompt);
		const satisfiedMembership = conditions.length === 1 && once && listInspection &&
			/\bif\s+it\s+is\s+already\s+present\s+once,\s*leave\s+the\s+file\s+unchanged\s*[.!]?$/i.test(prompt.trim());
		return {
			mode: "conditional",
			listInspection: satisfiedMembership ? { ...listInspection, exactlyOnce: once[1] } : undefined,
			headingCondition: match ? { heading: match[1], prepareWhenPresent: match[2] === "," } : undefined,
			context: "The request has a condition that has not been verified. Incise mutation tools are withheld. " +
				"Inspect as needed and explain whether the condition is satisfied; do not perform or claim an edit.",
		};
	}
	return undefined;
}
