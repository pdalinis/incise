/** Fully bounded typed assignments; file data resolves the property separately. */
export type TypedLiteral = { key: string; valueType: "string" | "integer" | "boolean" | "null"; value: string | number | boolean | null; explicitFrontmatter: boolean; preserveKey?: string };

export function mellumCoreOperation(operation: string, enabled: boolean): string {
	return enabled && operation === "frontmatter-set" ? "frontmatter-set-typed" : operation;
}

function decodedString(value: string): string {
	if (value.startsWith('"') && value.endsWith('"')) {
		try { const decoded = JSON.parse(value); if (typeof decoded === "string") return decoded; } catch { /* Keep unsupported YAML spellings literal. */ }
	} else if (value.startsWith("'") && value.endsWith("'")) return value.slice(1, -1).replace(/''/g, "'");
	return value;
}

/** Normalize only internal comparisons; published inspection receipts keep raw reader bytes. */
export function mellumReadablePacket(packet: Record<string, unknown>): Record<string, unknown> {
	const front = packet.frontmatter as Record<string, unknown> | undefined;
	if (!front || typeof front !== "object" || !Array.isArray(front.keys)) return packet;
	return { ...packet, frontmatter: { ...front, keys: front.keys.map(entry => entry && entry.type === "string" && typeof entry.value === "string"
		? { ...entry, value: decodedString(entry.value) } : entry) } };
}

export function typedLiteral(prompt: string): TypedLiteral | undefined {
	if (/[\r\n]/.test(prompt.trim())) return;
	let text = prompt.trim().replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i, "");
	const suffix = /\s+in\s+(?:(?:this\s+note['’]s|the)\s+)?frontmatter\s*[.!]?$/i;
	const explicitSuffix = suffix.test(text);
	text = text.replace(suffix, "");
	const match = /^(?:set|update|change)\s+(?:the\s+)?(frontmatter\s+)?(?:key\s+)?(`?[A-Za-z_][A-Za-z0-9_.\[\]-]*`?)(\s+frontmatter\s+(?:value|key))?\s+to\s+(?:the\s+)?(?:literal\s+)?(string|integer|boolean|null)(?:\s+("(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?))?(?:,\s*not\s+(?:a|an)\s+(boolean|string|integer|null))?(?:\s+without\s+changing\s+(`?[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*|\[\d+\])*`?))?\s*[.!]?$/i.exec(text);
	if (!match) return;
	const key = match[2];
	if (key.startsWith('`') !== key.endsWith('`')) return;
	const valueType = match[4].toLowerCase() as TypedLiteral["valueType"];
	let value: unknown;
	try { value = match[5] === undefined && valueType === "null" ? null : JSON.parse(match[5] ?? ""); } catch { return; }
	if (valueType === "string" ? typeof value !== "string" : valueType === "boolean" ? typeof value !== "boolean" :
		valueType === "integer" ? !Number.isSafeInteger(value) : value !== null) return;
	if (match[6]?.toLowerCase() === valueType) return;
	const target = key.replace(/^`|`$/g, ""), protectedKey = match[7];
	if (protectedKey && protectedKey.startsWith('`') !== protectedKey.endsWith('`')) return;
	const preserveKey = protectedKey?.replace(/^`|`$/g, "");
	if (preserveKey && (target === preserveKey || [target + '.', target + '['].some(prefix => preserveKey.startsWith(prefix)) ||
		[preserveKey + '.', preserveKey + '['].some(prefix => target.startsWith(prefix)))) return;
	return { key: target, valueType, value: value as TypedLiteral["value"], explicitFrontmatter: explicitSuffix || Boolean(match[1] || match[3]),
		...(preserveKey ? { preserveKey } : {}) };
}

/** These typed document properties must not be redirected to another operation family. */
export function typedLiteralRemedy(prompt: string, tool: string, args: Record<string, unknown>): string | undefined {
	const expected = typedLiteral(prompt);
	if (!expected || !["table_edit", "list_edit", "section_edit", "frontmatter_edit"].includes(tool)) return;
	if (tool === "frontmatter_edit" && args.action === "set" && args.key === expected.key && args.value === expected.value) return;
	return `The current request assigns metadata key ${JSON.stringify(expected.key)} the JSON value ${JSON.stringify(expected.value)}. ` +
		"Use the advertised typed metadata tool with that exact key and JSON value, after inspecting the metadata. " +
		"Another operation family, key or value would not perform this request. This call was not executed.";
}

/** Resolve an existing scalar through the version-matched keys result, including type changes. */
export function bindTypedLiteral(request: TypedLiteral, packet: Record<string, unknown>):
	{ hash: string; args: { key: string; value: TypedLiteral["value"]; must_exist: true }; unchanged: boolean } | undefined {
	if (typeof packet.hash !== "string" || !/^[a-f0-9]{64}$/.test(packet.hash) ||
		!packet.frontmatter || typeof packet.frontmatter !== "object" || Array.isArray(packet.frontmatter)) return;
	const keys = (packet.frontmatter as Record<string, unknown>).keys;
	if (!Array.isArray(keys)) return;
	const entries = keys.filter(entry => entry && typeof entry === "object" && entry.path === request.key);
	if (entries.length !== 1 || !["scalar", "null", "item", "block"].includes(entries[0].kind) ||
		["object", "array"].includes(entries[0].type) || typeof entries[0].value !== "string") return;
	if (request.preserveKey && keys.filter(entry => entry && typeof entry === "object" && entry.path === request.preserveKey).length !== 1) return;
	const current = entries[0].type === "string" ? decodedString(entries[0].value) : entries[0].value;
	return { hash: packet.hash, args: { key: request.key, value: request.value, must_exist: true },
		unchanged: entries[0].type === request.valueType && current === (request.value === null ? "" : String(request.value)) };
}
