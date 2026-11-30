#!/usr/bin/env node
/** Preserve the server's pre-parser output before another inference starts. */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { createSession, run } from "./pi_trial.mjs";
import { checkpointRecorder } from "./lfm3_diagnostic_trial.mjs";

const request = JSON.parse(readFileSync(0, "utf8"));
const session = await createSession(request);
const unsubscribe = session.subscribe(checkpointRecorder(request));
const originalFetch = globalThis.fetch;
let count = 0;
globalThis.fetch = async (input, init) => {
    const payload = typeof init?.body === "string" ? JSON.parse(init.body) : null;
    if (!Array.isArray(payload?.messages)) return originalFetch(input, init);
    // The only provider-input difference between conditions is this scale.
    payload.lora = [{ id: 0, scale: request.adapterScale }];
    init = { ...init, body: JSON.stringify(payload) };
    const tag = String(++count).padStart(4, "0");
    writeFileSync(join(request.traceDir, `request-${tag}.json`), `${JSON.stringify(payload)}\n`, { flag: "wx" });
    const response = await originalFetch(input, init);
    // Buffer a clone, leaving the provider's response body and request untouched.
    // With one exclusive slot, /slots still describes this completed request.
    const wire = await response.clone().text();
    const slotResponse = await originalFetch(`${request.endpoint.replace(/\/v1\/?$/, "")}/slots`);
    if (!slotResponse.ok) throw new Error(`Raw capture /slots failed: ${slotResponse.status}`);
    const slots = await slotResponse.json();
    writeFileSync(join(request.traceDir, `raw-${tag}.json`),
        `${JSON.stringify({ status: response.status, wire, slots })}\n`, { flag: "wx" });
    return response;
};
try {
    const result = await run(request, session);
    process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({ ...result, recorded_requests: count })}\n`);
} finally {
    globalThis.fetch = originalFetch;
    unsubscribe();
    session.dispose();
}
