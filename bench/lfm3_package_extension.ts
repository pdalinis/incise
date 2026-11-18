/** Fixture confinement around the frozen extracted npm package; no answer-submission tools. */
import { access, readFile, realpath, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import {
	createEditToolDefinition,
	createReadToolDefinition,
	createWriteToolDefinition,
	type ExtensionAPI,
} from "../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js";
import { pathToFileURL } from "node:url";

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
		const { default: incise } = await import(pathToFileURL(process.env.INCISE_LFM3_PACKAGE_EXTENSION!).href);
		await incise(confined);
	}
}
