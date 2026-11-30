import { writeFileSync } from "node:fs";
import { join } from "node:path";

/** Observe the response concurrently; never delay fetch's headers promise. */
export function responseCapture(request, originalFetch) {
    let count = 0;
    let pending = Promise.resolve(null);
    const drain = async () => {
        const error = await pending;
        if (error) throw error;
    };
    const fetch = async (input, init) => {
        const payload = typeof init?.body === "string" ? JSON.parse(init.body) : null;
        if (!Array.isArray(payload?.messages)) return originalFetch(input, init);
        // Prevent another inference from replacing the completed debug slot.
        await drain();
        payload.lora = [{ id: 0, scale: request.adapterScale }];
        const tag = String(++count).padStart(4, "0");
        writeFileSync(join(request.traceDir, `request-${tag}.json`), `${JSON.stringify(payload)}\n`, { flag: "wx" });
        const response = await originalFetch(input, { ...init, body: JSON.stringify(payload) });
        // Attach a rejection handler immediately, and surface capture errors at
        // the next request barrier or final drain instead of losing them.
        pending = (async () => {
            let wire = "";
            const decoder = new TextDecoder();
            try {
                for await (const chunk of response.clone().body) wire += decoder.decode(chunk, { stream: true });
                wire += decoder.decode();
                const slotResponse = await originalFetch(`${request.endpoint.replace(/\/v1\/?$/, "")}/slots`);
                if (!slotResponse.ok) throw new Error(`Raw capture /slots failed: ${slotResponse.status}`);
                const slots = await slotResponse.json();
                writeFileSync(join(request.traceDir, `raw-${tag}.json`),
                    `${JSON.stringify({ status: response.status, wire, slots })}\n`, { flag: "wx" });
                return null;
            } catch (error) {
                writeFileSync(join(request.traceDir, `capture-error-${tag}.json`),
                    `${JSON.stringify({ status: response.status, wire, error: String(error) })}\n`, { flag: "wx" });
                return error;
            }
        })();
        return response;
    };
    return { fetch, drain, get count() { return count; } };
}
