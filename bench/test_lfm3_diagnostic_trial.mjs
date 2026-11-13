import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { checkpointRecorder, fixtureState } from "./lfm3_diagnostic_trial.mjs";
import { createSession, run } from "./pi_trial.mjs";

test("turn four captures executed mutations before continuation changes the file", () => {
	const root = mkdtempSync(join(tmpdir(), "incise-lfm3-checkpoint-"));
	try {
		const cwd = join(root, "trial");
		const traceDir = join(root, "traces");
		mkdirSync(cwd);
		mkdirSync(traceDir);
		mkdirSync(join(cwd, ".agent"));
		const fixture = join(cwd, "example.md");
		const recorder = checkpointRecorder({ cwd, fixture, traceDir, maxTurns: 8 }, () => 1000);
		for (let turn = 1; turn <= 5; turn++) {
			writeFileSync(fixture, `state after turn ${turn}\n`);
			recorder({ type: "turn_end", message: { role: "assistant", content: [], turn }, toolResults: [] });
		}
		const fourth = JSON.parse(readFileSync(join(traceDir, "turn-0004.json"), "utf8"));
		const fifth = JSON.parse(readFileSync(join(traceDir, "turn-0005.json"), "utf8"));
		assert.equal(fourth.final_document, "state after turn 4\n");
		assert.equal(fourth.messages.length, 4);
		assert.equal(fifth.final_document, "state after turn 5\n");
		assert.deepEqual(fourth.off_target_files, []);
		for (let turn = 6; turn <= 9; turn++) {
			recorder({ type: "turn_end", message: { role: "assistant", content: [], turn }, toolResults: [] });
		}
		assert.equal(existsSync(join(traceDir, "turn-0008.json")), true);
		assert.equal(existsSync(join(traceDir, "turn-0009.json")), false);
		assert.equal(JSON.parse(readFileSync(join(traceDir, "turn-0004.json"), "utf8")).messages.length, 4);
	} finally {
		rmSync(root, { recursive: true, force: true });
	}
});

test("fixture deletion and off-target files are visible in snapshots", () => {
	const cwd = mkdtempSync(join(tmpdir(), "incise-lfm3-offtarget-"));
	try {
		writeFileSync(join(cwd, "other.md"), "unexpected\n");
		const state = fixtureState(cwd, join(cwd, "missing.md"));
		assert.equal(state.fixture_missing, true);
		assert.deepEqual(state.off_target_files, ["other.md"]);
	} finally {
		rmSync(cwd, { recursive: true, force: true });
	}
});

test("real Pi loop executes turn-four writes before snapshot and honors both budgets", async () => {
	const savedFetch = globalThis.fetch;
	const keys = ["INCISE_LFM3_CWD", "INCISE_LFM3_FIXTURE", "INCISE_LFM3_ARM"];
	const savedEnv = keys.map((key) => process.env[key]);
	try {
		for (const maxTurns of [4, 8]) {
			const root = mkdtempSync(join(tmpdir(), "incise-lfm3-sdk-probe-"));
			let session;
			try {
				const cwd = join(root, "trial");
				const traceDir = join(root, "traces");
				mkdirSync(cwd);
				mkdirSync(traceDir);
				mkdirSync(join(cwd, ".agent"));
				const fixture = join(cwd, "probe.md");
				writeFileSync(fixture, "state 0\n");
				process.env.INCISE_LFM3_CWD = cwd;
				process.env.INCISE_LFM3_FIXTURE = "probe.md";
				process.env.INCISE_LFM3_ARM = "baseline";
				const request = {
					cwd, traceDir, fixture, maxTurns, agentDir: join(cwd, ".agent"),
					extension: resolve("bench/lfm3_extension.ts"),
					piSdk: resolve("plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js"),
					endpoint: "http://127.0.0.1:1/v1", tools: ["read", "edit", "write"],
					model: { id: "checkpoint-probe", name: "checkpoint-probe", reasoning: false },
					prompt: "Run the checkpoint instrumentation probe.", recordProviderRequests: true,
				};
				session = await createSession(request);
				const unsubscribe = session.subscribe(checkpointRecorder(request));
				let requests = 0;
				globalThis.fetch = async () => {
					requests += 1;
					const toolTurn = requests <= 5;
					const delta = toolTurn ? {
						role: "assistant", tool_calls: [{ index: 0, id: `probe-${requests}`, type: "function",
							function: { name: "write", arguments: JSON.stringify({ path: "probe.md", content: `state ${requests}\n` }) } }],
					} : { role: "assistant", content: "Done." };
					const chunk = (delta, finish_reason) => ({ id: `response-${requests}`, object: "chat.completion.chunk",
						created: 0, model: "checkpoint-probe", choices: [{ index: 0, delta, finish_reason }] });
					return new Response(`data: ${JSON.stringify(chunk(delta, null))}\n\n` +
						`data: ${JSON.stringify(chunk({}, toolTurn ? "tool_calls" : "stop"))}\n\n` +
						"data: [DONE]\n\n", { headers: { "Content-Type": "text/event-stream" } });
				};
				const result = await run(request, session);
				unsubscribe();
				assert.equal(requests, maxTurns === 4 ? 4 : 6);
				assert.equal(result.provider_requests.length, requests);
				assert.equal(JSON.parse(readFileSync(join(traceDir, "turn-0004.json"), "utf8")).final_document, "state 4\n");
				assert.equal(readFileSync(fixture, "utf8"), maxTurns === 4 ? "state 4\n" : "state 5\n");
			} finally {
				globalThis.fetch = savedFetch;
				session?.dispose();
				rmSync(root, { recursive: true, force: true });
			}
		}
	} finally {
		globalThis.fetch = savedFetch;
		keys.forEach((key, index) => {
			if (savedEnv[index] === undefined) delete process.env[key];
			else process.env[key] = savedEnv[index];
		});
	}
});
