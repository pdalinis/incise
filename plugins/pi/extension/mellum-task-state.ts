import { bindLiteralRequest, type LiteralBinding, type LiteralReaders } from "./literal-binding.ts";

export interface MellumTaskState {
	kind: "set-checked";
	list: string;
	item: string;
	checked: boolean;
	requiredParent: string;
}

function name(raw: string): string | undefined {
	const trimmed=raw.trim(), quoted=/^(?:"([^"\r\n]+)"|“([^”\r\n]+)”)$/.exec(trimmed);
	const value=quoted ? quoted[1] ?? quoted[2] : trimmed;
	if (!value || value!==value.trim() || value.length>240 || /["“”\r\n]/.test(value)) return;
	if (!quoted && (/[.,:;!?]/.test(value) || /\b(?:and|or|if|unless|when|then|also|not|before|after|wait|ask)\b/i.test(value))) return;
	return value;
}

/** Own the complete checkbox-state request and explicit parent-preservation clause. */
export function literalMellumTaskState(prompt: string): MellumTaskState | undefined {
	const text=prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i,"");
	if (/[\r\n]/.test(text)) return;
	const tail=String.raw`\.\s*(?:keep|leave|retain)\s+it\s+nested\s+(?:under|beneath)\s+(.+?)\s*[.!]?$`;
	let match=new RegExp(String.raw`^(?:in|under|within)\s+(.+?),\s*(?:mark|set|make)\s+(.+?)\s+(?:(?:as|to)\s+)?(done|complete|completed|checked|unchecked|pending)`+tail,"i").exec(text);
	let list: string|undefined, item: string|undefined, state: string|undefined, parent: string|undefined;
	if (match) [list,item,state,parent]=[name(match[1]),name(match[2]),match[3],name(match[4])];
	else {
		match=new RegExp(String.raw`^(?:mark|set|make)\s+(.+?)\s+(?:(?:as|to)\s+)?(done|complete|completed|checked|unchecked|pending)\s+(?:in|under|within)\s+(.+?)`+tail,"i").exec(text);
		if (match) [list,item,state,parent]=[name(match[3]),name(match[1]),match[2],name(match[4])];
		else {
			match=new RegExp(String.raw`^(?:in|under|within)\s+(.+?),\s*(check|uncheck|tick|untick|complete)\s+(.+?)`+tail,"i").exec(text);
			if (match) [list,item,state,parent]=[name(match[1]),name(match[3]),match[2],name(match[4])];
		}
	}
	if (!list || !item || !parent || !state || item===parent) return;
	return {kind:"set-checked",list,item,checked:!["pending","unchecked","uncheck","untick"].includes(state.toLowerCase()),requiredParent:parent};
}

/** Preserve only an actual unique parent-child relation observed at the input hash. */
export async function bindMellumTaskState(request: MellumTaskState, readers: LiteralReaders): Promise<LiteralBinding|undefined> {
	const summary=await readers.lists();
	if (!summary || !/^[a-f0-9]{64}$/.test(summary.hash) || !Array.isArray(summary.value)) return;
	const parts=(value:string)=>value.split(">").map(p=>p.trim());
	const wanted=parts(request.list);
	const selected=summary.value.filter(entry=>{
		const actual=parts(entry.heading);
		return wanted.every(Boolean) && actual.length>=wanted.length && wanted.every((p,i)=>p===actual[actual.length-wanted.length+i]);
	});
	if (selected.length!==1) return;
	const current=await readers.items(selected[0]);
	if (!current || current.hash!==summary.hash || !Array.isArray(current.value)) return;
	const tasks=current.value.filter(item=>item.text===request.item), parents=current.value.filter(item=>item.text===request.requiredParent);
	if (tasks.length!==1 || parents.length!==1 || typeof tasks[0].checked!=="boolean") return;
	const task=tasks[0], parent=parents[0], index=current.value.indexOf(parent);
	if (index>=current.value.indexOf(task) || task.parent!==index || !Number.isInteger(task.depth) ||
		!Number.isInteger(parent.depth) || task.depth<=parent.depth) return;
	return bindLiteralRequest(request,{
		outline:readers.outline,
		async lists(){return summary;},
		async items(){return current;},
	});
}
