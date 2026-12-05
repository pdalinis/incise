function requestBody(prompt: string): string {
	return prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
}

/** Interpret only a leading clear command about the actual inspected task. */
export function taskClearMeaning(prompt: string, item: string): "state" | "remove" | "ambiguous" | undefined {
	const body = requestBody(prompt);
	if (!/^(?:please\s+)?clear\b/i.test(body) || !item) return;
	let quoted = false, escaped = false, end = body.length;
	for (let i=0;i<body.length;i++) {
		const c=body[i];
		if (escaped) { escaped=false; continue; }
		if (c==="\\" && quoted) { escaped=true; continue; }
		if (c==='"' || c==='“' || c==='”') { quoted=!quoted; continue; }
		if (!quoted && (/[.;!?]/.test(c) || /^,?\s*but\b/i.test(body.slice(i)))) {end=i;break;}
	}
	const clause=body.slice(0,end),escape=(s:string)=>s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
	const literal=new RegExp(escape(item),"gi");
	if (!literal.test(clause)) return;
	const instructions=clause.replace(literal," ").replace(/"(?:[^"\\]|\\.)*"|“[^”]*”|`[^`]*`/g," ");
	if (/\bwithout\s+(?:deleting|removing|erasing)\b|\b(?:do\s+not|don't)\s+(?:delete|remove|erase)\b/i.test(instructions)) return "state";
	if (/\b(?:delet(?:e|ing)|remov(?:e|ing)|eras(?:e|ing))\b/i.test(instructions)) return "remove";
	if (/\b(?:checkbox|checkmark|check|tick|unchecked|uncheck|incomplete|undone)\b/i.test(instructions)) return "state";
	return "ambiguous";
}

/** A veto only; this wording does not authorize a replacement or a raw rewrite. */
export function preservesSurvivingNumbers(prompt: string): boolean {
	const body=requestBody(prompt).replace(/"(?:[^"\\]|\\.)*"|“[^”]*”|`[^`]*`/g," ");
	return /\b(?:preserve|keep|retain)\b[^.!?;\r\n]{0,120}\b(?:existing|current|original)\s+numbers\s+(?:of|on|for)\s+(?:the\s+)?(?:surviving|remaining)\s+(?:items|entries)\b/i.test(body);
}

export type MellumClarificationKind = "task-clear" | "number-labels";
export class MellumIntentClarification extends Error {
	readonly kind: MellumClarificationKind;
	readonly target?: { heading: string; ordinal: number; item: string };
	constructor(message: string, kind: MellumClarificationKind,
		target?: { heading: string; ordinal: number; item: string }) { super(message); this.kind=kind; this.target=target; }
	question(): string {
		return this.kind === "task-clear"
			? "This attempted edit was not executed. Should I uncheck the task or delete the item? Reply uncheck or delete."
			: "This attempted edit was not executed. Incise list edits renumber surviving entries. May I renumber them consecutively? Reply allow renumbering or keep unchanged.";
	}
}
