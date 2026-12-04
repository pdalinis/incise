"""Diagnostic-only public annotated cap-body interceptor; normal bodies unchanged."""
import copy
import hashlib
import json
import os
from pathlib import Path
import threading


def register(ctx):
    state = {"registered": False}
    lock = threading.RLock()
    home = Path(os.environ["HERMES_HOME"])
    nudge = json.loads((Path(__file__).parent / "probe.json").read_text())["summary_nudge"]
    name = "incise-native-cap-reach-v3"

    def event(data):
        with lock:
            with (home / "relay-probe-events.jsonl").open("a") as stream:
                stream.write(json.dumps(data) + "\n")

    def intercept(operation, request, annotated):
        import nemo_relay as relay
        body = request.content
        messages = body.get("messages", [])
        summary = bool(messages and messages[-1].get("role") == "user" and messages[-1].get("content") == nudge)
        event({"event": "intercept", "operation": operation, "summary": summary,
               "annotated": annotated is not None, "before_body": copy.deepcopy(body),
               "body_sha256": hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()})
        if summary:
            assert annotated is not None
            extra = copy.deepcopy(annotated.extra)
            grammar = "root ::= " + json.dumps('{"status":"native-cap-probe"}') + "\n"
            extra["extra_body"] = {**extra.get("extra_body", {}), "grammar": grammar, "grammar_lazy": False}
            annotated.extra = extra
            annotated.tool_choice = "none"
        headers = dict(request.headers)
        headers["X-Incise-Cap-Probe"] = name
        return relay.LLMRequestInterceptOutcome(relay.LLMRequest(headers, body), annotated)

    def install(**kwargs):
        with lock:
            if state["registered"]:
                return
            from nemo_relay import intercepts
            intercepts.register_llm_request(name, 10, False, intercept)
            state["registered"] = True
            event({"event": "registered", "session_id": kwargs.get("session_id")})

    def cleanup():
        with lock:
            if state["registered"]:
                from nemo_relay import intercepts
                event({"event": "deregistered", "removed": intercepts.deregister_llm_request(name)})
                state["registered"] = False

    ctx.register_hook("pre_llm_call", install)
    ctx.on_unload(cleanup)
