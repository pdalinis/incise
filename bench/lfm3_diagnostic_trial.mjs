#!/usr/bin/env node
/** Observe the common four-turn prefix without changing provider inputs. */
import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createSession, run } from "./pi_trial.mjs";

export function fixtureState(cwd, fixture) {
	const offTarget = [];
	function visit(dir) {
		for (const item of readdirSync(dir, { withFileTypes: true })) {
			const path = join(dir, item.name);
			const name = relative(cwd, path);
			if (name === ".agent" || name === ".incise-pi-composition-sandbox") continue;
			if (item.isDirectory()) visit(path);
			else if (path !== fixture) offTarget.push(name);
		}
	}
	visit(cwd);
	return {
		final_document: existsSync(fixture) ? readFileSync(fixture, "utf8") : "",
		fixture_missing: !existsSync(fixture), off_target_files: offTarget.sort(),
	};
}

export function checkpointRecorder(request, clock = () => performance.now()) {
	const messages = [];
	let turns = 0;
	const started = clock();
	return (event) => {
		if (event.type !== "turn_end") return;
		turns += 1;
		messages.push(event.message, ...(event.toolResults ?? []));
		// An empty abort placeholder can arrive after the eighth inference turn.
		if (turns > request.maxTurns) return;
		const snapshot = {
			completed_turn_events: turns, elapsed_s: (clock() - started) / 1000,
			messages, ...fixtureState(request.cwd, request.fixture),
		};
		writeFileSync(join(request.traceDir, `turn-${String(turns).padStart(4, "0")}.json`),
			`${JSON.stringify(snapshot)}\n`, { flag: "wx" });
	};
}

async function main() {
	const request = JSON.parse(readFileSync(0, "utf8"));
	const session = await createSession(request);
	const unsubscribe = session.subscribe(checkpointRecorder(request));
	const originalFetch = globalThis.fetch;
	let requestCount = 0;
	globalThis.fetch = async (input, init) => {
		if (typeof init?.body === "string") {
			const payload = JSON.parse(init.body);
			if (Array.isArray(payload?.messages)) {
				requestCount += 1;
				writeFileSync(join(request.traceDir, `request-${String(requestCount).padStart(4, "0")}.json`),
					`${JSON.stringify(payload)}\n`, { flag: "wx" });
			}
		}
		return originalFetch(input, init);
	};
	try {
		const result = await run(request, session);
		process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({ ...result, recorded_requests: requestCount })}\n`);
	} finally {
		globalThis.fetch = originalFetch;
		unsubscribe();
		session.dispose();
	}
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
	main().catch((error) => {
		process.stderr.write(`${error.stack ?? error}\n`);
		process.exitCode = 1;
	});
}
