/** Benchmark-only success framing around the unchanged integrated package. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import packaged from "./lfm3_package_extension.ts";

export const QUERY_COMPLETION_GUIDANCE = "Query complete. The JSON above contains every matching row for the host-resolved query in the tool description, in source order. matched counts these returned rows; total counts all source data rows before filtering. Zero or multiple matches are valid complete results. Answer the user's question from these rows now: if matched is zero, say there are no matches; otherwise include all matches. Preserve raw cell text and counts. No further file read or query is needed for this request.";

export function withQueryGuidance<T extends { isError?: boolean; details?: any; content?: any[] }>(result: T, enabled: boolean): T {
	if (!enabled || result.isError || result.details?.validated !== true || result.details?.hostComputed !== true ||
		result.content?.length !== 1 || result.content[0]?.type !== "text" || typeof result.content[0].text !== "string") return result;
	return { ...result, content: [{ ...result.content[0], text: `${result.content[0].text}\n\n${QUERY_COMPLETION_GUIDANCE}` }] };
}

export default async function extension(pi: ExtensionAPI) {
	const enabled = process.env.INCISE_LFM3_QUERY_GUIDANCE === "1";
	const wrapped = new Proxy(pi, {
		get(target, property) {
			if (property === "registerTool") return (definition: any) => {
				if (definition.name !== "table_query") return target.registerTool(definition);
				return target.registerTool({ ...definition,
					async execute(id: string, params: any, ...rest: any[]) {
						return withQueryGuidance(await definition.execute(id, params, ...rest), enabled);
					},
				});
			};
			const value = Reflect.get(target, property);
			return typeof value === "function" ? value.bind(target) : value;
		},
	});
	await packaged(wrapped);
}
