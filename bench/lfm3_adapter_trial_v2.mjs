#!/usr/bin/env node
import { readFileSync } from "node:fs";
import { createSession, run } from "./pi_trial.mjs";
import { checkpointRecorder } from "./lfm3_diagnostic_trial.mjs";
import { responseCapture } from "./lfm3_capture.mjs";

const request = JSON.parse(readFileSync(0, "utf8"));
const session = await createSession(request);
const unsubscribe = session.subscribe(checkpointRecorder(request));
const originalFetch = globalThis.fetch;
const capture = responseCapture(request, originalFetch);
globalThis.fetch = capture.fetch;
try {
    const result = await run(request, session);
    await capture.drain();
    process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({ ...result, recorded_requests: capture.count })}\n`);
} finally {
    globalThis.fetch = originalFetch;
    unsubscribe();
    session.dispose();
}
