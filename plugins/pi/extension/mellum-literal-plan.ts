/** Fully owned literal requests. File addresses are resolved separately by Incise. */
import { literalRequest, type LiteralRequest } from "./literal-requests.ts";
import { typedLiteral, bindTypedLiteral, type TypedLiteral } from "./mellum-typed.ts";
import { bindLiteralRequest, type LiteralReaders, type Snapshot } from "./literal-binding.ts";

export interface LiteralBody {
	section: string;
	body: string;
	preservedChild?: string;
}
type CompoundStep = Extract<LiteralRequest, { kind: "set-checked" | "append" }> | TypedLiteral;
export type CompoundLiteral = [CompoundStep, CompoundStep];

function requestText(prompt: string): string | undefined {
	const text = prompt.trim();
	if (/[\r\n]/.test(text)) return;
	return text.replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
}

function title(value: string): string | undefined {
	const text = value.trim().replace(/^"([^"\r\n]+)"$/, "$1");
	return text && text.length <= 240 && !/["\r\n.!?;]/.test(text) ? text : undefined;
}

export function literalBody(prompt: string): LiteralBody | undefined {
	const text = requestText(prompt);
	if (text === undefined) return;
	const found = /^(?:replace|rewrite)\s+(?:only\s+)?(?:the\s+)?(?:own\s+)?(?:body|content|text)\s+(?:directly\s+)?(?:under|beneath)\s+(.+?)\s+with\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?(?:\s+(?:keep\s+(.+?)\s+unchanged|preserve\s+(?:all\s+)?(?:its\s+|the\s+)?descendants)\s*[.!]?)?$/i.exec(text);
	if (!found) return;
	const section = title(found[1]);
	const preservedChild = found[3] === undefined ? undefined : title(found[3]);
	if (!section || (found[3] !== undefined && !preservedChild) || preservedChild === section.split(">").at(-1)?.trim()) return;
	let body: unknown;
	try { body = JSON.parse(found[2]); } catch { return; }
	if (typeof body !== "string" || !body.trim() || body.length > 4000) return;
	return { section, body, ...(preservedChild ? { preservedChild } : {}) };
}

/** Explicit frontmatter domain is required when the scalar type is implicit. */
function metadataLiteral(text: string): TypedLiteral | undefined {
	const typed = typedLiteral(text);
	if (typed) return typed;
	const found = /^(?:set|update)\s+(?:the\s+)?frontmatter\s+(`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)\s+to\s+("(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9]\d*))\s*[.!]?$/i.exec(text);
	if (!found || found[1].startsWith("`") !== found[1].endsWith("`")) return;
	let value: unknown;
	try { value = JSON.parse(found[2]); } catch { return; }
	if (typeof value === "number" && !Number.isSafeInteger(value)) return;
	const valueType = value === null ? "null" : typeof value === "number" ? "integer" : typeof value;
	if (!["null", "string", "integer", "boolean"].includes(valueType)) return;
	return { key: found[1].replace(/^`|`$/g, ""), value: value as TypedLiteral["value"],
		valueType: valueType as TypedLiteral["valueType"], explicitFrontmatter: true };
}

/** Split one sequencing delimiter outside JSON strings, quoted titles and keys. */
function twoClauses(text: string): [string, string] | undefined {
	let quote: string | undefined, escaped = false;
	const parts: string[] = [];
	let start = 0;
	for (let i = 0; i < text.length; i++) {
		const char = text[i];
		if (quote) {
			if (escaped) escaped = false;
			else if (char === "\\" && quote === '"') escaped = true;
			else if (char === quote) quote = undefined;
			continue;
		}
		if (char === '"' || char === "`") { quote = char; continue; }
		const delimiter = /^(?:,?\s+then\s+|,?\s+and\s+(?:then\s+)?)/i.exec(text.slice(i));
		if (delimiter) {
			parts.push(text.slice(start, i).trim());
			i += delimiter[0].length - 1;
			start = i + 1;
		}
	}
	if (quote) return;
	parts.push(text.slice(start).trim());
	return parts.length === 2 && parts.every(Boolean) ? parts as [string, string] : undefined;
}

function paragraphLiteral(text:string):Extract<LiteralRequest,{kind:"append"}>|undefined {
	const m=/^append\s+("(?:[^"\\\r\n]|\\.)*")\s+as\s+(?:a\s+)?new\s+paragraph\s+to\s+(.+?)\s*[.!]?$/i.exec(text);
	if(!m)return;const section=title(m[2]);let value:unknown;
	try{value=JSON.parse(m[1]);}catch{return;}
	if(!section||/\b(?:if|unless|then|and|also|before|after|when|wait|ask|only|except)\b/i.test(section)||
		typeof value!=="string"||!value.trim()||value.length>4000||/[\r\n]/.test(value)||
		/^ {0,3}(?:#{1,6}(?:\s|$)|[-+*](?:\s|$)|\d+[.)](?:\s|$)|\|)/.test(value))return;
	return {kind:"append",section,text:value};
}

/** Own either a checkbox/scalar pair or two ordered literal paragraph additions.
 * Other plans stay with the ordinary tools; never compile a partial request.
 */
export function compoundLiteral(prompt: string): CompoundLiteral | undefined {
	const text = requestText(prompt)?.replace(/\.\s*complete\s+both\s+edits\s*[.!]?$/i, "");
	if (!text) return;
	const clauses = twoClauses(text);
	if (!clauses) return;
	const firstList = literalRequest(clauses[0]), secondList = literalRequest(clauses[1]);
	const firstMeta = metadataLiteral(clauses[0]), secondMeta = metadataLiteral(clauses[1]);
	if (firstList?.kind === "set-checked" && secondMeta) return [firstList, secondMeta];
	if (firstMeta && secondList?.kind === "set-checked") return [firstMeta, secondList];
	const firstAppend=paragraphLiteral(clauses[0]),secondAppend=paragraphLiteral(clauses[1]);
	if(firstAppend&&secondAppend)return [firstAppend,secondAppend];
}

export async function bindCompoundLiteral(request: CompoundLiteral, readers: LiteralReaders & {
	keys(): Promise<Snapshot<Record<string, unknown>> | undefined>;
}): Promise<{ hash: string; operations: { operation: string; arguments: Record<string, unknown> }[]; unchanged: boolean; readers: string[] } | undefined> {
	let hash: string | undefined, unchanged = true;
	const readNames=new Set<string>();
	const operations: { operation: string; arguments: Record<string, unknown> }[] = [];
	for (const step of request) {
		if ("kind" in step) {
			const binding = await bindLiteralRequest(step, readers, true);
			if (!binding || (hash !== undefined && binding.hash !== hash)) return;
			for(const name of binding.readers)readNames.add(name);
			hash = binding.hash;
			unchanged &&= binding.unchanged === true;
			// Core deliberately refuses an already-correct checkbox. Its reader
			// proof remains valid under the shared input hash; execute only work
			// still needed. Typed metadata setters do support a no-op assertion.
			if (!binding.unchanged) operations.push({ operation: binding.operation, arguments: binding.arguments });
		} else {
			const packet = await readers.keys();
			readNames.add("keys");
			if (!packet || packet.hash !== packet.value.hash) return;
			const binding = bindTypedLiteral(step, packet.value);
			if (!binding || (hash !== undefined && binding.hash !== hash)) return;
			hash = binding.hash;
			unchanged &&= binding.unchanged;
			operations.push({ operation: "frontmatter-set-typed", arguments: binding.args });
		}
	}
	return hash && operations.length >= 1 ? { hash, operations, unchanged, readers:[...readNames] } : undefined;
}
