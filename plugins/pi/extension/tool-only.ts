/** Experimental runtime negotiation for already selected, host-owned actions. */
export const STRICT_PREPARED_WRITES: ReadonlySet<string> = new Set([
	"section_rename_target", "section_replace_target", "section_insert_target",
	"section_append_target", "section_delete_target", "section_set_level_target",
	"frontmatter_clear", "frontmatter_set_string", "frontmatter_set_integer",
	"frontmatter_set_boolean", "frontmatter_create_target", "frontmatter_delete_target",
	"frontmatter_release_target", "list_remove_target", "list_append_target", "list_set_checked_target",
	"table_add_row_target", "table_delete_row_target", "table_update_cell_target",
]);

export function toolOnlyRequested(value = process.env.INCISE_SENSENOVA_TOOL_ONLY): boolean {
	if (value === undefined || value === "" || value === "0") return false;
	if (value === "1") return true;
	throw new Error("INCISE_SENSENOVA_TOOL_ONLY must be 0 or 1.");
}

function record(value: unknown): value is Record<string, unknown> {
	return !!value && typeof value === "object" && !Array.isArray(value);
}

export function toolOnlyPayload(payload: unknown): Record<string, unknown> {
	if (!record(payload) || !record(payload.tool_choice) || payload.tool_choice.type !== "function" ||
		!record(payload.tool_choice.function) || !Array.isArray(payload.tools) || !Array.isArray(payload.messages)) {
		throw new Error("Strict Incise actions require a current named prepared action.");
	}
	const name = payload.tool_choice.function.name;
	if (!["approval_request_target", "table_query"].includes(String(name)) && !STRICT_PREPARED_WRITES.has(String(name))) {
		throw new Error("This action is not eligible for experimental strict output.");
	}
	const matches = payload.tools.filter(tool => record(tool) && tool.type === "function" &&
		record(tool.function) && tool.function.name === name);
	const tool = matches.length === 1 && record(matches[0].function) ? matches[0].function : undefined;
	const schema = tool?.parameters;
	if (!record(schema) || schema.type !== "object" || !record(schema.properties) ||
		Object.keys(schema.properties).length || schema.additionalProperties !== false ||
		(schema.required !== undefined && (!Array.isArray(schema.required) || schema.required.length))) {
		throw new Error("Strict Incise actions require one advertised empty, closed argument schema.");
	}
	if (!record(payload.chat_template_kwargs) || payload.chat_template_kwargs.enable_thinking !== false ||
		payload.parallel_tool_calls !== false || payload.response_format !== undefined || payload.grammar !== undefined) {
		throw new Error("Strict Incise actions require thinking and parallel calls disabled, without a competing output format.");
	}
	if (Object.hasOwn(payload.chat_template_kwargs, "incise_tool_only") && payload.chat_template_kwargs.incise_tool_only !== true) {
		throw new Error("The provider's incise_tool_only setting conflicts with the requested strict mode.");
	}
	return { ...payload, chat_template_kwargs: { ...payload.chat_template_kwargs, incise_tool_only: true } };
}

export class ToolOnlyRuntime {
	private verified: { key: string; fingerprint: string } | undefined;
	private readonly request: typeof fetch;

	constructor(request: typeof fetch = fetch) { this.request = request; }

	async prepare(payload: unknown, model: { id: string; baseUrl: string }, signal?: AbortSignal): Promise<Record<string, unknown>> {
		const selected = toolOnlyPayload(payload);
		const base = new URL(model.baseUrl);
		if (base.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(base.hostname) ||
			base.username || base.password || base.search || base.hash || !/\/v1\/?$/.test(base.pathname)) {
			throw new Error("Experimental strict Incise actions currently require a local HTTP llama.cpp /v1 endpoint.");
		}
		base.pathname = base.pathname.replace(/v1\/?$/, "");
		const options = (): RequestInit => ({ redirect: "error", signal: signal
			? AbortSignal.any([signal, AbortSignal.timeout(5000)]) : AbortSignal.timeout(5000) });
		const props = async (): Promise<string> => {
			const response = await this.request(new URL("props", base), options());
			if (!response.ok) throw new Error("Cannot verify the local strict-output runtime: /props is unavailable.");
			return JSON.stringify(await response.json());
		};
		const fingerprint = await props();
		const key = base.href + "\0" + model.id;
		if (this.verified?.key === key && this.verified.fingerprint === fingerprint) return selected;
		const probe = {
			model: model.id, messages: [{ role: "user", content: "Check parser capability without generating a response." }],
			tools: [{ type: "function", function: { name: "incise_probe_empty_action",
				parameters: { type: "object", properties: {}, additionalProperties: false } } }],
			tool_choice: { type: "function", function: { name: "incise_probe_empty_action" } } as unknown,
			parallel_tool_calls: false, chat_template_kwargs: { enable_thinking: false, incise_tool_only: true } as Record<string, unknown>,
		};
		const apply = async (body: typeof probe): Promise<Response> => this.request(new URL("apply-template", base), {
			...options(), method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
		});
		const strict = await apply(probe);
		if (!strict.ok) throw new Error("The local server does not accept experimental strict Incise actions.");
		const strictResult: unknown = await strict.json();
		const normal = await apply({ ...probe, chat_template_kwargs: { enable_thinking: false } });
		if (!normal.ok) throw new Error("Cannot verify the local parser's normal mode.");
		const normalResult: unknown = await normal.json();
		if (!record(strictResult) || typeof strictResult.prompt !== "string" || !record(normalResult) ||
			strictResult.prompt !== normalResult.prompt) throw new Error("The strict runtime changed the model prompt.");
		const invalid = await apply({ ...probe, tool_choice: "auto" });
		const refusal = await invalid.text();
		if (invalid.status !== 400 || !refusal.includes("incise_tool_only")) {
			throw new Error("The server does not enforce incise_tool_only; use the qualified patched runtime.");
		}
		if (await props() !== fingerprint) throw new Error("The model server changed during strict-output verification; retry after it is stable.");
		this.verified = { key, fingerprint };
		return selected;
	}
}
