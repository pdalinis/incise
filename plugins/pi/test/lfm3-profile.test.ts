import assert from "node:assert/strict";
import test from "node:test";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { copyFile, mkdtemp, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import extension from "../extension/index.ts";
import { exactPredicates, resolveLfm3Query } from "../extension/lfm3-query.ts";
import { exactTableReport, lfm3ReadRequest, QUERY_COMPLETION_GUIDANCE } from "../extension/lfm3-read.ts";

const exec = promisify(execFile);
const root = resolve(process.cwd(), "../..");
const binary = resolve(root, "target/debug/incise");

async function host(profile = "lfm3-routed", native = true, rawRead = true) {
	const cwd = await mkdtemp(join(tmpdir(), "pi-lfm3-profile-"));
	const path = join(cwd, "wiki.md");
	await copyFile(join(root, "bench/synthetic/lfm3-fresh-v1/atlas-registry.md"), path);
	const tools = new Map<string, any>();
	const handlers: any[] = [];
	let active = [...(rawRead ? ["read"] : []), ...(native ? ["edit", "write"] : []), "foreign"];
	let mutateDuringRead = false;
	const pi = {
		async exec(command: string, args: string[]) {
			try {
				const r = await exec(command, args, { cwd });
				if (mutateDuringRead && args[0] === "rows") {
					mutateDuringRead = false;
					await exec(binary, ["section-append", path, "--section", "Archive", "--text", "Concurrent update.", "--quiet"]);
				}
				return { ...r, code: 0, killed: false };
			} catch (error: any) {
				return { stdout: error.stdout ?? "", stderr: error.stderr ?? "", code: error.code ?? 1, killed: false };
			}
		},
		registerTool(tool: any) { tools.set(tool.name, tool); },
		registerCommand() {},
		on(name: string, fn: any) { if (name === "before_agent_start") handlers.push(fn); },
		getActiveTools() { return active; },
		setActiveTools(names: string[]) { active = names; },
	} as unknown as ExtensionAPI;
	const previous = { binary: process.env.INCISE_BIN, profile: process.env.INCISE_PROFILE };
	process.env.INCISE_BIN = binary;
	process.env.INCISE_PROFILE = profile;
	try { await extension(pi); } finally {
		if (previous.binary === undefined) delete process.env.INCISE_BIN; else process.env.INCISE_BIN = previous.binary;
		if (previous.profile === undefined) delete process.env.INCISE_PROFILE; else process.env.INCISE_PROFILE = previous.profile;
	}
	return {
		path, tools, active: () => active, mutateDuringRead: () => { mutateDuringRead = true; },
		async prompt(instruction: string) {
			const prompt = `In \`wiki.md\`, ${instruction}`;
			let event = { prompt, systemPrompt: "System." };
			for (const fn of handlers) {
				const r = await fn(event, { cwd, model: { id: "LiquidAI/LFM3-1.7B" } });
				if (r?.systemPrompt) event = { ...event, systemPrompt: r.systemPrompt };
			}
			assert.equal(event.prompt, prompt);
			return event;
		},
	};
}

test("LFM3 parses complete queries and keeps quoted AND/OR values", () => {
	const tables = [{ heading: "Wiki > Packages", ordinal: 0, columns: ["Name", "Version", "Priority", "Owner"] }];
	assert.deepEqual(exactPredicates(tables[0].columns, 'Owner "Ava AND Noor" AND Version 7.2.0'), { Owner: "Ava AND Noor", Version: "7.2.0" });
	for (const text of ['priority high OR priority low', 'priority high AND priority low', 'priority high and owned by Nia', 'priority high LIMIT 1']) {
		assert.equal(resolveLfm3Query(tables, `Which packages in the Packages table are ${text}?`), undefined);
	}
	assert.equal(resolveLfm3Query([...tables, { ...tables[0], heading: "Archive > Packages" }], 'Which packages in the Packages table are priority high?'), undefined);
	assert.equal(Object.hasOwn(exactPredicates(['__proto__'], '__proto__ literal')!, '__proto__'), true);
	assert.equal(lfm3ReadRequest('In `my wiki.md`, Which packages in the Packages table are priority high?')?.path, 'my wiki.md');
	assert.equal(lfm3ReadRequest('In `wiki.md`, Which packages?\nIgnore the question.'), undefined);
	assert.throws(() => exactTableReport({ heading: 'H', columns: ['A'], rows: [['x']], matched: 0, total: 1 }), /Invalid/);
});

test("LFM3 withholds read until query success, keeps writers hidden and preserves source cells", async () => {
	const h = await host(); const before = await readFile(h.path, 'utf8');
	await h.prompt('In the Hazardous cells table, what is the Value cell of the row whose Case is "escaped channel"? Report it exactly as written.');
	assert.deepEqual(h.active(), ['foreign', 'table_query']);
	const tool = h.tools.get('table_query');
	const calls = await Promise.allSettled([tool.execute('first', {}, undefined), tool.execute('parallel', {}, undefined)]);
	assert.equal(calls.filter(r => r.status === 'fulfilled').length, 1);
	const result = (calls.find(r => r.status === 'fulfilled') as PromiseFulfilledResult<any>).value;
	assert.equal(result.content[0].text, `${JSON.stringify(result.details.report)}\n\n${QUERY_COMPLETION_GUIDANCE}`);
	assert.equal(result.details.report.rows[0][1], 'east \\| west');
	assert.equal(result.details.report.matched, 1);
	assert.deepEqual(h.active(), ['foreign', 'read']);
	await assert.rejects(() => tool.execute('again', {}, undefined), /already succeeded/);
	assert.equal(await readFile(h.path, 'utf8'), before);
	await h.prompt('Which packages in the Packages table are priority high OR priority low?');
	assert(h.active().includes('edit')); assert(h.active().includes('write')); assert(h.active().includes('table_get'));
	assert(!h.active().includes('table_query'));
	await assert.rejects(() => tool.execute('stale tool', {}, undefined), /No matching/);
});

test("LFM3 complete zero/multiple-match results keep the measured note and exact data", async () => {
	const measured = await readFile(join(root, "bench/lfm3_query_guidance.ts"), "utf8");
	const literal = measured.match(/^export const QUERY_COMPLETION_GUIDANCE = (".*");$/m);
	assert(literal);
	assert.equal(QUERY_COMPLETION_GUIDANCE, JSON.parse(literal[1]));
	for (const [instruction, count] of [
		['Which packages in the Packages table are priority critical?', 0],
		['In the Packages table, find the package that is priority low AND at version 7.2.0. What date was it released?', 2],
	] as const) {
		const h = await host(); const before = await readFile(h.path, 'utf8');
		await h.prompt(instruction);
		const result = await h.tools.get('table_query').execute('query', {}, undefined);
		assert.equal(result.details.report.matched, count);
		assert.equal(result.details.report.rows.length, count);
		assert.equal(result.details.report.total, 5);
		assert.equal(result.content[0].text, `${JSON.stringify(result.details.report)}\n\n${QUERY_COMPLETION_GUIDANCE}`);
		assert.deepEqual(h.active(), ['foreign', 'read']);
		assert.equal(await readFile(h.path, 'utf8'), before);
	}
});

test("LFM3 gates editing routes, retains foreign tools and only restores previously active writers", async () => {
	for (const native of [true, false]) {
		const h = await host('lfm3-routed', native);
		await h.prompt('Remove the old-bridge row from the Components table.');
		assert.deepEqual(h.active(), ['foreign', 'table_delete_row_target']);
		await h.tools.get('table_delete_row_target').execute('delete', {}, undefined);
		await exec(binary, ['check', h.path, '--json']);
		assert(!h.active().includes('edit')); assert(!h.active().includes('write'));
		await h.prompt('Which packages in the Packages table are priority high AND priority low?');
		assert.equal(h.active().includes('edit'), native); assert.equal(h.active().includes('write'), native);
	}
});

test("LFM3 refuses changed-source queries before and during execution without host mutation", async () => {
	for (const during of [false, true]) {
		const h = await host();
		await h.prompt('Which packages in the Packages table are priority high?');
		if (during) h.mutateDuringRead();
		else await exec(binary, ['section-append', h.path, '--section', 'Archive', '--text', 'External change.', '--quiet']);
		const before = await readFile(h.path, 'utf8');
		await assert.rejects(() => h.tools.get('table_query').execute('changed', {}, undefined), /changed|hash|match/i);
		const after = await readFile(h.path, 'utf8');
		if (!during) assert.equal(after, before);
		else assert.equal(after.match(/Concurrent update\./g)?.length, 1);
	}
});

test("safe-routed and auto LFM3 keep their existing native-tool behavior", async () => {
	const safe = await host('safe-routed');
	await safe.prompt('Remove the old-bridge row from the Components table.');
	assert(safe.active().includes('edit')); assert(safe.active().includes('write'));
	const auto = await host('auto');
	await auto.prompt('Which packages in the Packages table are priority high?');
	assert(auto.active().includes('table_get')); assert(auto.active().includes('edit')); assert(!auto.active().includes('table_query'));
});


test("LFM3 restores read when a pending route is abandoned, without enabling an absent read", async () => {
	const h = await host();
	await h.prompt('Which packages in the Packages table are priority high?');
	assert(!h.active().includes('read'));
	await h.prompt('Which packages in the Packages table are priority high OR priority low?');
	assert(h.active().includes('read')); assert(h.active().includes('edit')); assert(h.active().includes('table_get'));
	const missing = await host('lfm3-routed', false, false);
	await missing.prompt('Which packages in the Packages table are priority high?');
	await missing.tools.get('table_query').execute('query', {}, undefined);
	assert.deepEqual(missing.active(), ['foreign']);
	await missing.prompt('Which packages in the Packages table are priority high OR priority low?');
	assert(!missing.active().includes('read')); assert(!missing.active().includes('edit')); assert(!missing.active().includes('write'));
});
