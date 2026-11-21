/** Benchmark-only durable execution provenance around the frozen guided package. */
import type { ExtensionAPI } from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import packaged from "./lfm3_package_extension.ts";

export const EXECUTED_QUERY_PREFIX = "Executed query: ";

export function withExecutedQuery<T extends { isError?: boolean; details?: any; content?: any[] }>(result: T, enabled: boolean): T {
	if (!enabled || result.isError || result.details?.validated !== true || result.details?.hostComputed !== true ||
		!result.details.query || typeof result.details.query !== "object" || Array.isArray(result.details.query) ||
		!result.details.query.filter || typeof result.details.query.filter !== "object" || Array.isArray(result.details.query.filter) ||
		Object.keys(result.details.query.filter).length === 0 ||
		result.content?.length !== 1 || result.content[0]?.type !== "text" || typeof result.content[0].text !== "string") return result;
	return { ...result, content: [{ ...result.content[0], text: `${EXECUTED_QUERY_PREFIX}${JSON.stringify(result.details.query)}\n\n${result.content[0].text}` }] };
}

export default async function extension(pi: ExtensionAPI) {
	const enabled = process.env.INCISE_LFM3_QUERY_RECEIPT === "1";
	const wrapped = new Proxy(pi, {
		get(target, property) {
			if (property === "registerTool") return (definition: any) => {
				if (definition.name !== "table_query") return target.registerTool(definition);
				return target.registerTool({ ...definition,
					async execute(id: string, params: any, ...rest: any[]) {
						return withExecutedQuery(await definition.execute(id, params, ...rest), enabled);
					},
				});
			};
			const value = Reflect.get(target, property);
			return typeof value === "function" ? value.bind(target) : value;
		},
	});
	await packaged(wrapped);
}
