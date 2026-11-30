import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createServer } from "node:http";
import { once } from "node:events";
import test from "node:test";
import { responseAudit } from "./wiki_capture_audit.mjs";

const init = { body: JSON.stringify({ messages: [] }) };
async function fixture(t, fetch) {
    const traceDir = await mkdtemp(join(tmpdir(), "incise-capture-audit-"));
    t.after(() => rm(traceDir, { recursive: true, force: true }));
    return { audit: responseAudit({ traceDir }, fetch), record: async (n = 1) => JSON.parse(await readFile(join(traceDir, `audit-${String(n).padStart(4, "0")}.json`), "utf8")) };
}
function bytes(record, expected) {
    assert.deepEqual(Buffer.from(record.body_base64, "base64"), expected);
    assert.equal(record.body_bytes, expected.length);
    assert.equal(record.body_sha256, createHash("sha256").update(expected).digest("hex"));
}
test("complete bytes and response are unchanged, including split UTF-8", async t => {
    const expected = Buffer.from("data: café\n\ndata: [DONE]\n\n");
    const h = await fixture(t, async () => new Response(new ReadableStream({ start(c) { c.enqueue(expected.subarray(0, 10)); c.enqueue(expected.subarray(10)); c.close(); } })));
    const response = await h.audit.fetch("http://localhost/model", init);
    assert.deepEqual(Buffer.from(await response.arrayBuffer()), expected);
    await h.audit.drain(); const record = await h.record();
    assert.equal(record.terminal, "eof"); bytes(record, expected);
});
test("cancelled stream retains an incomplete UTF-8 prefix without decoding loss", async t => {
    const expected = Buffer.from([0x64, 0x61, 0x74, 0x61, 0xc3]);
    let sent = false;
    const h = await fixture(t, async () => new Response(new ReadableStream({ pull(c) { if (!sent) { sent = true; c.enqueue(expected); } else return new Promise(resolve => setTimeout(() => { c.error(new Error("cancelled")); resolve(); }, 20)); } })));
    const response = await h.audit.fetch("http://localhost/model", init);
    await assert.rejects(response.arrayBuffer(), /cancelled/); await h.audit.drain();
    const record = await h.record(); assert.equal(record.terminal, "body_error"); bytes(record, expected);
});
test("failure before response headers is retained and propagated", async t => {
    const h = await fixture(t, async () => { throw new Error("aborted before headers"); });
    await assert.rejects(h.audit.fetch("http://localhost/model", init), /before headers/);
    await h.audit.drain(); const record = await h.record();
    assert.equal(record.terminal, "fetch_error"); assert.equal(record.status, null); bytes(record, Buffer.alloc(0));
});
test("request tags remain distinct; slot reads are not model generations", async t => {
    const h = await fixture(t, async () => new Response("body"));
    await (await h.audit.fetch("http://localhost/slots")).text();
    await (await h.audit.fetch("http://localhost/model", init)).text();
    await (await h.audit.fetch("http://localhost/model", init)).text();
    await h.audit.drain(); assert.equal(h.audit.count, 2);
    assert.equal((await h.record(1)).tag, "0001"); assert.equal((await h.record(2)).tag, "0002");
});

test("actual loopback HTTP cancellation retains the received prefix", async t => {
    const prefix = Buffer.from('data: {"text":"caf\xc3', 'latin1');
    const server = createServer((_req, response) => {
        response.writeHead(200, { "Content-Type": "text/event-stream" }); response.write(prefix);
    });
    server.listen(0, "127.0.0.1"); await once(server, "listening");
    t.after(() => { server.closeAllConnections(); server.close(); });
    const h = await fixture(t, globalThis.fetch);
    const controller = new AbortController();
    const response = await h.audit.fetch(`http://127.0.0.1:${server.address().port}/model`, { ...init, method: "POST", signal: controller.signal });
    const reader = response.body.getReader(); assert.deepEqual(Buffer.from((await reader.read()).value), prefix);
    // Give both readers the streamed chunk before cancelling the HTTP body.
    await new Promise(resolve => setTimeout(resolve, 20)); controller.abort();
    await assert.rejects(reader.read()); await h.audit.drain();
    const record = await h.record(); assert.equal(record.terminal, "body_error"); bytes(record, prefix);
});
