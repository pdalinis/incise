/** Opt-in byte-exact response audit, including failed/cancelled requests. */
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { join } from "node:path";

export function responseAudit(request, originalFetch) {
    let count = 0;
    const pending = [];
    const fetch = async (input, init) => {
        const payload = typeof init?.body === "string" ? JSON.parse(init.body) : null;
        if (!Array.isArray(payload?.messages)) return originalFetch(input, init);
        const tag = String(++count).padStart(4, "0");
        const save = record => writeFileSync(join(request.traceDir, `audit-${tag}.json`), JSON.stringify({
            schema_version: 1, tag, ...record,
        }) + "\n", { flag: "wx" });
        let response;
        try { response = await originalFetch(input, init); }
        catch (error) {
            save({ terminal: "fetch_error", status: null, body_bytes: 0, body_base64: "", body_sha256: createHash("sha256").update("").digest("hex"), error: String(error) });
            throw error;
        }
        // Audit failure is surfaced by drain; it must never become an unhandled
        // rejection or alter the response delivered to the SDK.
        pending.push((async () => {
            const chunks = [];
            let terminal = "eof", error;
            try {
                for await (const chunk of response.clone().body) chunks.push(Buffer.from(chunk));
            } catch (caught) { terminal = "body_error"; error = String(caught); }
            const bytes = Buffer.concat(chunks);
            save({ terminal, status: response.status, headers: [...response.headers],
                body_bytes: bytes.length, body_base64: bytes.toString("base64"),
                body_sha256: createHash("sha256").update(bytes).digest("hex"), ...(error ? { error } : {}) });
        })().then(() => null, error => error));
        return response;
    };
    return { fetch, get count() { return count; }, async drain() {
        for (const task of pending) { const error = await task; if (error) throw error; }
    } };
}
