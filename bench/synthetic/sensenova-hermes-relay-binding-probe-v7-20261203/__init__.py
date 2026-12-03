"""Diagnostic transport-only owner binding through public NeMo APIs."""
import copy
import json
import os
from pathlib import Path
import secrets
import threading

HEADER = "X-Incise-Owner-Probe"
NAME = "incise-native-binding-probe-v7"
SCHEMA = "hermes.relay.runtime.v1"


class Binding:
    def __init__(self):
        self.lock = threading.RLock()
        self.owners = {}
        self.tokens = {}
        self.parents = {}

    def drop(self, key):
        owner = self.owners.pop(key, None)
        self.tokens = {k: v for k, v in self.tokens.items() if v is not owner}
        self.parents = {k: v for k, v in self.parents.items() if v is not owner}

    def begin(self, session_id, task_id, turn_id):
        with self.lock:
            key = (session_id, task_id)
            self.drop(key)
            if all(isinstance(x, str) and x for x in (*key, turn_id)):
                self.owners[key] = {"session_id": session_id, "task_id": task_id,
                                    "turn_id": turn_id, "native": None}

    def stamp(self, request, session_id, task_id, turn_id, api_request_id):
        with self.lock:
            owner = self.owners.get((session_id, task_id))
            headers = request.get("extra_headers", {})
            if (owner is None or owner["turn_id"] != turn_id
                    or not isinstance(api_request_id, str) or not api_request_id
                    or not isinstance(headers, dict)
                    or any(str(k).lower() == HEADER.lower() for k in headers)):
                return None
            token = secrets.token_hex(32)
            self.tokens[token] = owner
            return {**request, "extra_headers": {**headers, HEADER: token}}

    def observe(self, scope, body):
        with self.lock:
            metadata = scope.get("metadata")
            if (scope.get("name") != "hermes.logical_llm_call"
                    or not isinstance(metadata, dict)
                    or metadata.get("hermes.relay.schema_version") != SCHEMA
                    or not isinstance(metadata.get("hermes.relay.runtime_instance"), str)
                    or not metadata["hermes.relay.runtime_instance"]
                    or not isinstance(scope.get("parent_uuid"), str) or not scope["parent_uuid"]):
                return None
            parent = (metadata["hermes.relay.runtime_instance"], scope["parent_uuid"])
            role = metadata.get("hermes.call_role")
            if role == "primary":
                headers = body.get("extra_headers")
                if not isinstance(headers, dict):
                    return None
                token = headers.get(HEADER)
                if not isinstance(token, str):
                    return None
                owner = self.tokens.get(token)
                if owner is None or self.owners.get((owner["session_id"], owner["task_id"])) is not owner:
                    return None
                if (owner["native"] not in (None, parent)
                        or (parent in self.parents and self.parents[parent] is not owner)):
                    return None
                owner["native"] = parent
                self.parents[parent] = owner
            elif role == "iteration_summary":
                owner = self.parents.get(parent)
                if owner is None:
                    return None
            else:
                return None
            return {k: owner[k] for k in ("session_id", "task_id", "turn_id")}

    def end(self, session_id):
        with self.lock:
            for key in list(self.owners):
                if key[0] == session_id:
                    self.drop(key)

    def clear(self):
        with self.lock:
            self.owners.clear()
            self.tokens.clear()
            self.parents.clear()


def register(ctx):
    import nemo_relay as relay
    from nemo_relay import intercepts, scope

    home = Path(os.environ["HERMES_HOME"])
    binding = Binding()
    lock = threading.RLock()
    state = {"registered": False}

    def event(value):
        with lock:
            with (home / "relay-probe-events.jsonl").open("a") as stream:
                stream.write(json.dumps(value) + "\n")

    def intercept(operation, request, annotated):
        handle = scope.get_handle()
        current = {key: getattr(handle, key) for key in
                   ("uuid", "name", "parent_uuid", "metadata")}
        owner = binding.observe(current, request.content)
        event({"event": "intercept", "operation": operation, "scope": current,
               "owner": owner, "before_body": copy.deepcopy(request.content)})
        headers = dict(request.headers)
        headers["X-Incise-Cap-Probe"] = NAME
        return relay.LLMRequestInterceptOutcome(relay.LLMRequest(headers, request.content), annotated)

    def begin(*, session_id="", task_id="", turn_id="", **kwargs):
        binding.begin(session_id, task_id, turn_id)
        event({"event": "begin", "session_id": session_id, "task_id": task_id, "turn_id": turn_id})
        with lock:
            if not state["registered"]:
                intercepts.register_llm_request(NAME, 10, False, intercept)
                state["registered"] = True

    def stamp(*, request, next_call, session_id="", task_id="", turn_id="", api_request_id="", **kwargs):
        updated = binding.stamp(request, session_id, task_id, turn_id, api_request_id)
        event({"event": "stamp", "session_id": session_id, "task_id": task_id,
               "turn_id": turn_id, "api_request_id": api_request_id, "stamped": updated is not None})
        return next_call(updated if updated is not None else request)

    def end(*, session_id="", **kwargs):
        binding.end(session_id)
        event({"event": "end", "session_id": session_id})

    def cleanup():
        binding.clear()
        with lock:
            if state["registered"]:
                event({"event": "deregistered", "removed": intercepts.deregister_llm_request(NAME)})
                state["registered"] = False

    ctx.register_hook("pre_llm_call", begin)
    ctx.register_hook("on_session_end", end)
    ctx.register_middleware("llm_execution", stamp)
    ctx.on_unload(cleanup)
