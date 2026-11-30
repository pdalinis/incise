import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { CASES, probeCase } from './wiki_cancel_probe.mjs';

const piSdk = fileURLToPath(new URL('../plugins/pi/node_modules/@earendil-works/pi-coding-agent/dist/index.js', import.meta.url));
const examples = [{ ...CASES[0], earlyHeaders: false }, { ...CASES[0], earlyHeaders: true }, { ...CASES[1], earlyHeaders: true }];
for (const example of examples) test(`actual SDK and both production observers propagate ${example.id} cancellation (early headers: ${example.earlyHeaders})`, async t => {
    const work = await mkdtemp(join(tmpdir(), 'incise-sdk-cancel-'));
    t.after(() => rm(work, { recursive: true, force: true }));
    let active = false, disconnected = 0, requests = 0, payload;
    const server = createServer((request, response) => {
        if (request.url === '/slots') {
            response.writeHead(200, { 'Content-Type': 'application/json' });
            response.end(JSON.stringify([{ is_processing: active }])); return;
        }
        assert.equal(request.url, '/v1/chat/completions');
        requests++; active = true;
        response.on('close', () => { if (!response.writableEnded) disconnected++; active = false; });
        let body = '';
        request.on('data', chunk => { body += chunk; });
        request.on('end', () => {
            payload = JSON.parse(body);
            if (example.trigger === 'request' && example.earlyHeaders) {
                response.writeHead(200, { 'Content-Type': 'text/event-stream' }); response.flushHeaders();
            }
            if (example.trigger === 'delta') {
                response.writeHead(200, { 'Content-Type': 'text/event-stream' });
                response.write('data: ' + JSON.stringify({ id: 'public-cancel', object: 'chat.completion.chunk',
                    choices: [{ index: 0, delta: { role: 'assistant', content: '1\n' }, finish_reason: null }] }) + '\n\n');
            }
            // Deliberately leave the response open. The client must disconnect;
            // there is no fake EOF or timer that can make cleanup pass.
        });
    });
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
    t.after(() => { server.closeAllConnections(); server.close(); });
    const summary = await probeCase({ work, piSdk, endpoint: `http://127.0.0.1:${server.address().port}/v1` }, example);
    assert.equal(summary.valid, true);
    assert.equal(requests, 1); assert.equal(disconnected, 1); assert.equal(active, false);
    assert.equal(summary.headers_seen_at_abort, example.earlyHeaders);
    assert.equal(payload.cache_prompt, false);
    assert.equal(payload.max_tokens, 8192);
    assert.equal(payload.chat_template_kwargs.enable_thinking, true);
    const audit = JSON.parse(await readFile(join(work, example.id, 'trace/audit-0001.json'), 'utf8'));
    assert.equal(audit.terminal, example.earlyHeaders ? 'body_error' : 'fetch_error');
    if (example.trigger === 'delta') assert.ok(audit.body_bytes > 0);
    else assert.equal(audit.body_bytes, 0);
});
