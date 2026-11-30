#!/usr/bin/env node
/** Live capture or deterministic provider simulation through the same Pi session. */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { createSession, run } from "./pi_trial.mjs";
import { checkpointRecorder } from "./lfm3_diagnostic_trial.mjs";
import { responseCapture } from "./lfm3_profile_capture.mjs";

const request = JSON.parse(readFileSync(0, "utf8"));
const session = await createSession(request);
const unsubscribe = session.subscribe(checkpointRecorder(request));
const originalFetch = globalThis.fetch;
const capture = responseCapture(request, originalFetch);
let simulated = 0;
if (request.mockCalls) {
    globalThis.fetch = async (_input, init) => {
        const payload = JSON.parse(init.body);
        const index = simulated++;
        writeFileSync(join(request.traceDir, `request-${String(index + 1).padStart(4, "0")}.json`),
            `${JSON.stringify(payload)}\n`, { flag: "wx" });
        const call = request.mockCalls[index];
        const delta = call ? { tool_calls: [{ index: 0, id: `mock-${index}`, type: "function",
            function: { name: call.name, arguments: JSON.stringify(call.arguments) } }] } : { content: "Done." };
        const chunks = [
            { choices: [{ index: 0, delta: { role: "assistant", ...delta }, finish_reason: null }] },
            { choices: [{ index: 0, delta: {}, finish_reason: call ? "tool_calls" : "stop" }],
                usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } },
        ].map(chunk => ({ id: `preflight-${index}`, object: "chat.completion.chunk", ...chunk }));
        return new Response(chunks.map(chunk => `data: ${JSON.stringify(chunk)}\n\n`).join("") + "data: [DONE]\n\n",
            { headers: { "Content-Type": "text/event-stream" } });
    };
} else globalThis.fetch = capture.fetch;
try {
    const result = await run(request, session);
    if (!request.mockCalls) await capture.drain();
    process.stdout.write(`PI_BENCH_RESULT=${JSON.stringify({ ...result,
        recorded_requests: request.mockCalls ? simulated : capture.count })}\n`);
} finally {
    globalThis.fetch = originalFetch;
    unsubscribe();
    session.dispose();
}
