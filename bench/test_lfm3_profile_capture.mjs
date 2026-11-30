import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { responseCapture } from "./lfm3_profile_capture.mjs";

test("headers return before a slow body; next request waits for capture", async () => {
    const dir = mkdtempSync(join(tmpdir(), "lfm3-capture-"));
    let finishBody;
    let completions = 0;
    const originalFetch = async (url) => {
        if (url.endsWith("/slots")) return Response.json([{ generated: "raw" }]);
        completions += 1;
        return new Response(new ReadableStream({ start(controller) {
            finishBody = () => { controller.enqueue(new TextEncoder().encode("body")); controller.close(); };
        } }));
    };
    try {
        const capture = responseCapture({ traceDir: dir, endpoint: "http://test/v1", adapterScale: 1 }, originalFetch);
        const init = { body: JSON.stringify({ messages: [], tools: ["unchanged"] }) };
        const timeout = new Promise((_, reject) => setTimeout(() => reject(new Error("fetch delayed headers")), 1000));
        const response = await Promise.race([capture.fetch("http://test/v1/chat/completions", init), timeout]);
        assert.equal(existsSync(join(dir, "raw-0001.json")), false);
        const second = capture.fetch("http://test/v1/chat/completions", init);
        await new Promise((resolve) => setTimeout(resolve, 20));
        assert.equal(completions, 1);
        finishBody();
        assert.equal(await response.text(), "body");
        const response2 = await second;
        assert.equal(completions, 2);
        finishBody();
        await response2.text();
        await capture.drain();
        assert.equal(JSON.parse(readFileSync(join(dir, "raw-0001.json"))).wire, "body");
        const payload = JSON.parse(readFileSync(join(dir, "request-0001.json")));
        assert.deepEqual(payload.tools, ["unchanged"]);
        assert.equal(Object.hasOwn(payload, "lora"), false);
    } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("a body failure preserves partial evidence and stops the next request", async () => {
    const dir = mkdtempSync(join(tmpdir(), "lfm3-capture-error-"));
    try {
        const capture = responseCapture({ traceDir: dir, endpoint: "http://test/v1", adapterScale: 0 }, async () =>
            new Response(new ReadableStream({ start(controller) { controller.error(new Error("broken stream")); } })));
        await capture.fetch("http://test/v1/chat/completions", { body: '{"messages":[]}' });
        await assert.rejects(capture.drain(), /broken stream/);
        assert.equal(existsSync(join(dir, "capture-error-0001.json")), true);
        await assert.rejects(capture.fetch("http://test/v1/chat/completions", { body: '{"messages":[]}' }), /broken stream/);
        assert.equal(capture.count, 1);
    } finally { rmSync(dir, { recursive: true, force: true }); }
});
