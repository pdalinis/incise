"""Public scope discovery only: never changes request bodies or responses."""
import copy
import json
import os
from pathlib import Path
import threading


def register(ctx):
    import nemo_relay as relay
    from nemo_relay import intercepts, scope, scope_local

    home = Path(os.environ["HERMES_HOME"])
    lock = threading.RLock()
    name = "incise-native-scope-probe-v5"
    local_handles = {}
    state = {"registered": False}

    def event(value):
        with lock:
            with (home / "relay-probe-events.jsonl").open("a") as stream:
                stream.write(json.dumps(value) + "\n")

    def current():
        try:
            handle = scope.get_handle()
            value = {key: getattr(handle, key) for key in
                     ("uuid", "name", "parent_uuid", "metadata", "data")}
            value["scope_type"] = str(handle.scope_type)
            return handle, value
        except Exception as error:
            return None, {"error": repr(error)}

    def local(operation, request, annotated):
        _, value = current()
        event({"event": "scope_local_intercept", "operation": operation, "scope": value})
        return relay.LLMRequestInterceptOutcome(request, annotated)

    def observe(kind, kwargs):
        handle, value = current()
        event({"event": kind, "scope": value, "identity": {
            key: kwargs.get(key) for key in
            ("session_id", "task_id", "turn_id", "api_request_id", "model", "provider")}})
        if handle is not None and value["uuid"] not in local_handles:
            try:
                scope_local.register_llm_request(handle, name + "-local", 5, False, local)
                local_handles[value["uuid"]] = handle
                event({"event": "scope_local_registered", "scope": value})
            except Exception as error:
                event({"event": "scope_local_registration_error", "scope": value, "error": repr(error)})

    def intercept(operation, request, annotated):
        _, value = current()
        event({"event": "intercept", "operation": operation, "scope": value,
               "before_body": copy.deepcopy(request.content)})
        headers = dict(request.headers)
        headers["X-Incise-Cap-Probe"] = name
        return relay.LLMRequestInterceptOutcome(relay.LLMRequest(headers, request.content), annotated)

    def install(**kwargs):
        with lock:
            observe("pre_llm_call", kwargs)
            if not state["registered"]:
                intercepts.register_llm_request(name, 10, False, intercept)
                state["registered"] = True
                event({"event": "registered"})

    def llm_request(**kwargs):
        with lock:
            observe("llm_request", kwargs)

    def cleanup():
        with lock:
            for uuid, handle in local_handles.items():
                try:
                    removed = scope_local.deregister_llm_request(handle, name + "-local")
                    event({"event": "scope_local_deregistered", "uuid": uuid, "removed": removed})
                except Exception as error:
                    event({"event": "scope_local_cleanup_error", "uuid": uuid, "error": repr(error)})
            if state["registered"]:
                event({"event": "deregistered", "removed": intercepts.deregister_llm_request(name)})
                state["registered"] = False

    ctx.register_hook("pre_llm_call", install)
    ctx.register_middleware("llm_request", llm_request)
    ctx.on_unload(cleanup)
