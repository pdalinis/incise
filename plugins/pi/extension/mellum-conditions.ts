import type { LiteralRequest } from "./literal-requests.ts";

function label(raw: string): string | undefined {
	const value=raw.trim(),quoted=/^(?:"([^"\r\n]+)"|“([^”\r\n]+)”)$/.exec(value);
	const name=quoted ? quoted[1] ?? quoted[2] : value;
	if (!name || name.length>240 || /["“”\r\n]/.test(name) || name.split(">").some(p=>!p.trim())) return;
	if (!quoted && (/[.!?;,:]/.test(name) || /\b(?:if|unless|then|and|also|before|after|when|wait|ask|not|except)\b/i.test(name))) return;
	return name;
}

/** Own the entire positive direct-child prerequisite and one literal append. */
export function mellumConditionalAppend(prompt: string): Extract<LiteralRequest,{kind:"append"}> | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	let request=prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i,"");
	request=request.replace(/\s*\.\s*(?:otherwise|if\s+not),?\s+(?:leave\s+(?:it|everything|(?:the\s+)?(?:file|note|document))\s+(?:untouched|unchanged|alone)|(?:do\s+not\s+edit|make\s+no\s+changes))\s*[.!]?$/i,"");
	let predicate: string,action: string;
	const first=/^(?:(?:only\s+)?if|provided(?:\s+that)?|assuming\s+that)\s+(.+?),\s*(?:then\s+)?((?:append|add|attach)\s+.+)$/i.exec(request);
	if (first) [,predicate,action]=first;
	else {
		const last=/^((?:append|add|attach)\s+.+?)\s+only\s+if\s+(.+?)\s*[.]?$/i.exec(request);
		if (!last) return;
		[,action,predicate]=last;
	}
	predicate=predicate.trim().replace(/[.]$/,"");action=action.trim().replace(/[.!]$/,"");
	let child: string | undefined,parent: string | undefined;
	const childFirst=/^(.+?)\s+(?:is|remains)(?:\s+still)?\s+(?:(?:a|the)\s+)?(?:direct\s+)?child(?:\s+section)?\s+of\s+(.+)$/i.exec(predicate);
	const directly=/^(.+?)\s+(?:is|remains)(?:\s+still)?\s+directly\s+(?:under|beneath)\s+(.+)$/i.exec(predicate);
	const parentFirst=/^(.+?)\s+(?:still\s+)?(?:has|contains)\s+(.+?)\s+as\s+(?:a|the)\s+(?:direct\s+)?child$/i.exec(predicate);
	if (childFirst || directly) {const match=(childFirst ?? directly)!;child=label(match[1]);parent=label(match[2]);}
	else if (parentFirst) {parent=label(parentFirst[1]);child=label(parentFirst[2]);}
	else return;
	if (!child || !parent || child.includes(">") || child===parent) return;
	const quoted='("(?:[^"\\\\\\r\\n]|\\\\.)*"|“[^”\\r\\n]*”)';
	const own=new RegExp('^(?:append|add|attach)\\s+'+quoted+'\\s+(?:(?:at|to)\\s+(?:the\\s+)?end\\s+of\\s+|to\\s+)(.+?)[’\']s\\s+own\\s+body$','i').exec(action);
	const simple=own ? undefined : new RegExp('^(?:append|add|attach)\\s+'+quoted+'\\s+(?:as\\s+(?:a\\s+)?(?:new\\s+)?paragraph\\s+)?to\\s+(.+?)(?:\\s+itself)?$','i').exec(action);
	const edit=own ?? simple;
	if (!edit || label(edit[2])!==parent) return;
	let text: unknown;
	try {text=edit[1].startsWith('“') ? edit[1].slice(1,-1) : JSON.parse(edit[1]);} catch {return;}
	if (typeof text!=="string" || !text || text!==text.trim() || text.length>4000 || /[\r\n]/.test(text)) return;
	return {kind:"append",section:parent,requiredChild:child,text};
}
