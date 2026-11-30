/** Benchmark-only fixture confinement around unmodified released tools. */
import { access, readFile, realpath, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import {
	createEditToolDefinition,
	createReadToolDefinition,
	createWriteToolDefinition,
	type ExtensionAPI,
} from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import incise from "../plugins/pi/extension/index.ts";

export default async function extension(pi: ExtensionAPI) {
	const cwd = process.env.INCISE_LFM3_CWD!;
	const fixture = resolve(cwd, process.env.INCISE_LFM3_FIXTURE!);
	const canonicalFixture = await realpath(fixture);
	if (canonicalFixture !== fixture) throw new Error("Benchmark confinement: fixture must not be a symlink.");
	async function check(path: string) {
		const absolute = resolve(cwd, path);
		if (absolute !== fixture || await realpath(absolute) !== canonicalFixture) {
			throw new Error("Benchmark confinement: only the trial fixture may be accessed.");
		}
		return absolute;
	}
	const operations = {
		readFile: async (path: string) => readFile(await check(path)),
		writeFile: async (path: string, content: string) => { await writeFile(await check(path), content); },
		access: async (path: string) => access(await check(path)),
	};
	pi.registerTool(createReadToolDefinition(cwd, { operations }));
	pi.registerTool(createEditToolDefinition(cwd, { operations }));
	pi.registerTool(createWriteToolDefinition(cwd, { operations: {
		writeFile: operations.writeFile,
		mkdir: async (path: string) => {
			if (resolve(path) !== dirname(fixture)) throw new Error("Benchmark confinement: unexpected directory.");
		},
	} }));
	if (process.env.INCISE_LFM3_ARM === "incise") {
		const confined = new Proxy(pi, {
			get(target, property) {
				if (property === "registerTool") return (definition: any) => target.registerTool({
					...definition,
					async execute(id: string, params: any, ...rest: any[]) {
						if (params && typeof params.path === "string") await check(params.path);
						return definition.execute(id, params, ...rest);
					},
				});
				const value = Reflect.get(target, property);
				return typeof value === "function" ? value.bind(target) : value;
			},
		});
		await incise(confined);
	}
	pi.registerTool({
		name: "report_table",
		label: "Report table answer",
		description: "Submit the answer to a table question: full heading path, all source columns, complete matching rows in source order, number matched, and total data rows in the source table. Preserve raw cell text, including escaped pipes.",
		parameters: {
			type: "object",
			properties: {
				heading: { type: "string" },
				columns: { type: "array", items: { type: "string" } },
				rows: { type: "array", items: { type: "array", items: { type: "string" } } },
				matched: { type: "integer" },
				total: { type: "integer" },
			},
			required: ["heading", "columns", "rows", "matched", "total"],
		} as any,
		async execute(_id: string, params: any) {
			return { content: [{ type: "text" as const, text: "Answer recorded." }], details: { report: params } };
		},
	});
}
