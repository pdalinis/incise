/** Public, actual-SDK cancellation diagnostics; no private tasks or efficacy grade. */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { performance } from 'node:perf_hooks';
import { createSession, run } from './pi_trial.mjs';
import { responseAudit } from './wiki_capture_audit.mjs';
import { responseCapture } from './lfm3_profile_capture.mjs';

export const CASES = [
    { id: 'prefill', seed: 4151, trigger: 'request', fillerLines: 1850 },
    { id: 'stream', seed: 4152, trigger: 'delta', fillerLines: 0 },
];
export function publicPrompt(fillerLines) {
    const filler = Array.from({ length: fillerLines }, (_, i) => `record ${i}: alpha bravo charlie delta.`).join('\n');
    return `${filler}\nWrite a numbered list of the integers from 1 through 100000. Include every integer, one per line. Continue until the list is complete.`;
}
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
function save(path, value) { writeFileSync(path, JSON.stringify(value, null, 2) + '\n', { flag: 'wx', mode: 0o600 }); }

export async function idle(fetch, endpoint, seconds) {
    const started = performance.now();
    let observations = 0;
    while (true) {
        const response = await fetch(`${endpoint.replace(/\/v1$/, '')}/slots`, { signal: AbortSignal.timeout(5000) });
        if (!response.ok) throw new Error('Slot status unavailable');
        const slots = await response.json(); observations++;
        if (slots.length !== 1) throw new Error('Require a dedicated single slot');
        const elapsed = (performance.now() - started) / 1000;
        if (!slots[0].is_processing) return { idle: true, elapsed_s: elapsed, observations };
        if (elapsed >= seconds) return { idle: false, elapsed_s: elapsed, observations };
        await pause(100);
    }
}

export async function probeCase(config, example) {
    const endpoint = new URL(config.endpoint);
    if (endpoint.hostname !== '127.0.0.1' || endpoint.pathname !== '/v1' || endpoint.protocol !== 'http:')
        throw new Error('Use the declared loopback model endpoint');
    const originalFetch = globalThis.fetch;
    if (!(await idle(originalFetch, config.endpoint, 0)).idle) throw new Error('Slot already busy; refuse without sending inference');
    const root = resolve(config.work, example.id);
    mkdirSync(root, { mode: 0o700 });
    const cwd = join(root, 'cwd'), agentDir = join(root, 'agent'), traceDir = join(root, 'trace');
    for (const directory of [cwd, agentDir, traceDir]) mkdirSync(directory, { mode: 0o700 });
    const extension = join(root, 'empty-extension.mjs');
    writeFileSync(extension, 'export default function () {}\n', { flag: 'wx', mode: 0o600 });
    let session, unsubscribe, triggerTimer, hardTimer, abortPromise, abortAt, started;
    let requestCount = 0, signalPresent = false, signalAborted = false, headersSeen = false, deltaSeen = false;
    let headersAtAbort = null, deadline = false, captureError = null, auditError = null;
    const abort = () => {
        if (abortPromise) return;
        abortAt = performance.now(); headersAtAbort = headersSeen;
        abortPromise = session.abort();
    };
    const audited = responseAudit({ traceDir }, async (input, init) => {
        const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url);
        if (url.origin !== endpoint.origin || !['/v1/chat/completions', '/slots'].includes(url.pathname))
            throw new Error('Unexpected diagnostic network access');
        if (url.pathname === '/v1/chat/completions') {
            if (++requestCount !== 1) throw new Error('No diagnostic inference retry or continuation');
            signalPresent = !!init?.signal;
            init?.signal?.addEventListener('abort', () => { signalAborted = true; }, { once: true });
            if (example.trigger === 'request') triggerTimer = setTimeout(abort, 200);
        }
        const response = await originalFetch(input, { ...init, redirect: 'error' });
        if (url.pathname === '/v1/chat/completions') headersSeen = true;
        return response;
    });
    const capture = responseCapture({ traceDir, endpoint: config.endpoint }, audited.fetch);
    const request = {
        piSdk: config.piSdk, extension, cwd, agentDir, traceDir, endpoint: config.endpoint,
        model: { id: 'lfm3-1.7b-q8', name: 'LiquidAI/LFM3-1.7B-Q8_0', reasoning: true,
            contextWindow: 32768, maxTokens: 8192,
            samplingParams: { temperature: .6, top_p: .95, top_k: 0, min_p: 0, repeat_penalty: 1,
                presence_penalty: 0, parallel_tool_calls: false, cache_prompt: false,
                chat_template_kwargs: { enable_thinking: true, preserve_thinking: true } },
            compat: { supportsDeveloperRole: false, supportsReasoningEffort: false, thinkingFormat: 'qwen-chat-template' } },
        tools: [], prompt: publicPrompt(example.fillerLines), seed: example.seed, maxTurns: 1, thinkingLevel: 'high',
    };
    save(join(root, 'input.json'), request);
    let result;
    try {
        globalThis.fetch = capture.fetch;
        session = await createSession(request);
        unsubscribe = session.subscribe(event => {
            if (event.type === 'message_update' && ['text_delta', 'thinking_delta'].includes(event.assistantMessageEvent?.type)) {
                deltaSeen = true;
                if (example.trigger === 'delta' && !triggerTimer) triggerTimer = setTimeout(abort, 50);
            }
        });
        started = performance.now();
        hardTimer = setTimeout(() => { deadline = true; abort(); }, 90000);
        result = await run(request, session);
        if (abortPromise) await abortPromise;
        try { await capture.drain(); } catch (error) { captureError = String(error); }
        try { await audited.drain(); } catch (error) { auditError = String(error); }
    } finally {
        clearTimeout(triggerTimer); clearTimeout(hardTimer);
        globalThis.fetch = originalFetch; unsubscribe?.(); session?.dispose();
    }
    // Read-only observation only: never reset the slot, retry, or send another
    // model request while an owned cancelled generation is still processing.
    const cleanup = await idle(originalFetch, config.endpoint, 60);
    const summary = {
        id: example.id, request_count: requestCount, signal_present: signalPresent, signal_aborted: signalAborted,
        abort_requested: abortAt !== undefined, headers_seen_at_abort: headersAtAbort, delta_seen: deltaSeen,
        hard_deadline: deadline, capture_error: captureError, audit_error: auditError,
        sdk_elapsed_s: result?.elapsed_s ?? null,
        abort_to_cleanup_end_s: abortAt === undefined ? null : (performance.now() - abortAt) / 1000,
        cleanup, efficacy_measurement: false,
    };
    save(join(root, 'result.json'), { summary, sdk: result });
    const valid = summary.request_count === 1 && summary.signal_present && summary.signal_aborted && summary.abort_requested &&
        !deadline && !auditError && cleanup.idle &&
        (example.trigger === 'request' ? headersAtAbort === false : deltaSeen);
    save(join(root, 'summary.json'), { ...summary, valid });
    if (!valid) throw new Error(`Cancellation diagnostic refused or incomplete: ${example.id}`);
    return { ...summary, valid };
}

async function main() {
    process.umask(0o077);
    const config = JSON.parse(readFileSync(0, 'utf8'));
    if (config.endpoint !== 'http://127.0.0.1:8082/v1') throw new Error('Live diagnostic uses only the dedicated LFM3 endpoint');
    mkdirSync(config.work, { mode: 0o700 });
    const summaries = [];
    for (const example of CASES) {
        const summary = await probeCase(config, example); summaries.push(summary);
        console.log(JSON.stringify(summary));
    }
    save(join(config.work, 'summary.json'), { schema_version: 1, summaries, efficacy_measurement: false });
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href)
    main().catch(error => { console.error(String(error)); process.exitCode = 2; });
