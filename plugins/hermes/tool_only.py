"""Opt-in actual model calls for already resolved, authorized prepared writes.

Only public Hermes middleware and NeMo request interception are used. Runtime
verification errors are raised inside the provider chain: Hermes deliberately
fails open on an execution middleware's own exception. No response is supplied
here, and all successful writes still cross the ordinary native tool handler.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
import json
import logging
import os
import secrets
import threading
import urllib.error
import urllib.request

from .relay_cap import MODEL, SCHEMA, local_chat

LOG = logging.getLogger(__name__)
HEADER = "X-Incise-Prepared-Owner"
WRITES = frozenset({
    "section_rename_target", "section_replace_target", "section_insert_target",
    "section_append_target", "section_delete_target", "section_set_level_target",
    "frontmatter_clear", "frontmatter_set_string", "frontmatter_set_integer",
    "frontmatter_set_boolean", "frontmatter_create_target", "frontmatter_delete_target",
    "frontmatter_release_target", "list_remove_target", "list_append_target", "list_set_checked_target",
    "table_add_row_target", "table_delete_row_target", "table_update_cell_target",
})


class StrictPreparedError(RuntimeError):
    """A recognized strict prepared request cannot safely reach the provider."""


def enabled():
    return (os.environ.get("INCISE_HERMES_TOOL_ONLY") == "1"
            and bool(os.environ.get("HERMES_NEMO_RELAY_PLUGINS_TOML")))


def empty_schema(schema):
    return (isinstance(schema, dict) and schema.get("type") == "object"
            and schema.get("properties") == {} and schema.get("additionalProperties") is False
            and ("required" not in schema or schema["required"] == []))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise StrictPreparedError("Strict Incise runtime verification refuses redirects.")


def _exchange(method, url, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method,
                                    headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        response = opener.open(request, timeout=5)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read(1024 * 1024 + 1)
        if len(body) > 1024 * 1024:
            raise StrictPreparedError("Strict Incise runtime verification response is too large.")
        return response.status, body


class RuntimeVerifier:
    """Bounded parser-only negotiation; never submits a completion request."""
    def __init__(self, exchange=None):
        self.exchange = exchange or _exchange
        self.lock = threading.RLock()
        self.verified = {}

    def verify(self, base_url, api_mode):
        if (not local_chat(base_url, api_mode)
                or any(ord(char) < 32 for char in base_url)):
            raise StrictPreparedError("Strict Incise prepared calls require local HTTP /v1 Chat Completions.")
        root = base_url.rstrip("/")[:-len("v1")]

        def props():
            status, body = self.exchange("GET", root + "props")
            value = json.loads(body)
            if (status != 200 or not isinstance(value, dict)
                    or value.get("model_alias") != MODEL
                    or not isinstance(value.get("build_info"), str) or not value["build_info"]):
                raise StrictPreparedError("Cannot verify the current strict Incise model runtime.")
            return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

        try:
            fingerprint = props()
            with self.lock:
                if self.verified.get(root) == fingerprint:
                    return
            probe = {
                "model": MODEL,
                "messages": [{"role": "user", "content": "Check parser capability without generating a response."}],
                "tools": [{"type": "function", "function": {
                    "name": "incise_probe_empty_action", "parameters": {
                        "type": "object", "properties": {}, "additionalProperties": False}}}],
                "tool_choice": {"type": "function", "function": {"name": "incise_probe_empty_action"}},
                "parallel_tool_calls": False,
                "chat_template_kwargs": {"enable_thinking": False, "incise_tool_only": True},
            }
            status, body = self.exchange("POST", root + "apply-template", probe)
            strict = json.loads(body)
            normal_probe = copy.deepcopy(probe)
            normal_probe["chat_template_kwargs"] = {"enable_thinking": False}
            normal_status, normal_body = self.exchange("POST", root + "apply-template", normal_probe)
            normal = json.loads(normal_body)
            if (status != 200 or normal_status != 200 or not isinstance(strict, dict)
                    or not isinstance(normal, dict) or not isinstance(strict.get("prompt"), str)
                    or strict["prompt"] != normal.get("prompt")):
                raise StrictPreparedError("The strict Incise parser changed or refused the normal prompt.")
            invalid = copy.deepcopy(probe)
            invalid["tool_choice"] = "auto"
            invalid_status, refusal = self.exchange("POST", root + "apply-template", invalid)
            if invalid_status != 400 or b"incise_tool_only" not in refusal:
                raise StrictPreparedError("The local server does not enforce incise_tool_only; use the qualified parser.")
            if props() != fingerprint:
                raise StrictPreparedError("The model runtime changed during strict Incise verification.")
            with self.lock:
                self.verified.pop(root, None)
                while len(self.verified) >= 8:
                    self.verified.pop(next(iter(self.verified)))
                self.verified[root] = fingerprint
        except StrictPreparedError:
            raise
        except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
            raise StrictPreparedError("Strict Incise runtime verification failed before completion transport.") from error


@dataclass(eq=False)
class Owner:
    key: tuple
    turn_id: str
    state: object
    spec: object
    endpoint: object = None
    native: object = None
    attempted: bool = False
    tokens: list = field(default_factory=list)


class PreparedCallRelay:
    def __init__(self, adapter, verifier=None):
        self.adapter = adapter
        self.verifier = verifier or RuntimeVerifier()
        self.lock = threading.RLock()
        self.owners = {}
        self.tokens = {}
        self.parents = {}
        self.relay = None
        self.closed = False
        self.name = "incise-strict-prepared-" + secrets.token_hex(16)

    @staticmethod
    def _trace(event, owner):
        path = os.environ.get("INCISE_HERMES_TRACE")
        if not path:
            return
        value = {"event": event, "session_id": owner.key[0], "task_id": owner.key[1],
                 "turn_id": owner.turn_id, "tool": owner.spec.schema["name"]}
        if owner.native is not None:
            value.update(native_runtime=owner.native[0], native_parent=owner.native[1])
        try:
            with open(path, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(value, separators=(",", ":")) + "\n")
        except OSError:
            LOG.debug("Strict prepared trace unavailable", exc_info=True)

    @staticmethod
    def _candidate(state):
        spec = getattr(state, "spec", None)
        return (state is not None and getattr(state, "sense_nova", False)
                and getattr(state, "policy", None) is None and not state.completed
                and spec is not None and spec.write and spec.schema.get("name") in WRITES
                and empty_schema(spec.schema.get("parameters")))

    def _current(self, owner):
        with self.adapter._lock:
            return (not self.closed and enabled() and self.owners.get(owner.key) is owner
                    and self.adapter._states.get(owner.key) is owner.state
                    and owner.state.turn_id == owner.turn_id and owner.state.spec is owner.spec)

    def _active(self, owner):
        return self._current(owner) and not owner.attempted and self._candidate(owner.state)

    def _drop(self, key):
        owner = self.owners.pop(key, None)
        if owner is not None:
            for token in owner.tokens:
                self.tokens.pop(token, None)
            if owner.native is not None and self.parents.get(owner.native) is owner:
                self.parents.pop(owner.native, None)

    def begin(self, *, session_id="", task_id="", turn_id="", model="", **kwargs):
        with self.lock:
            key = (session_id, task_id)
            self._drop(key)
            if (self.closed or not enabled() or model != MODEL
                    or not all(isinstance(value, str) and value for value in (*key, turn_id))):
                return
            with self.adapter._lock:
                state = self.adapter._states.get(key)
                if not self._candidate(state) or state.turn_id != turn_id:
                    return
                spec = state.spec
            if self.relay is None:
                try:
                    import nemo_relay as relay
                    relay.intercepts.register_llm_request(self.name, 10, False, self.intercept)
                    self.relay = relay
                except (ImportError, AttributeError, RuntimeError):
                    LOG.error("Strict Incise prepared calls require the supported public NeMo APIs.", exc_info=True)
                    return
            while len(self.owners) >= 256:
                self._drop(next(iter(self.owners)))
            self.owners[key] = Owner(key, turn_id, state, spec)

    def llm_execution(self, *, request, next_call, session_id="", task_id="", turn_id="",
                      model="", base_url=None, api_mode=None, **kwargs):
        updated = request
        with self.lock:
            owner = self.owners.get((session_id, task_id))
            if (owner is not None and owner.turn_id == turn_id and self._active(owner)
                    and model == MODEL and isinstance(request, dict)):
                headers = request.get("extra_headers")
                if headers is None:
                    headers = {}
                if isinstance(headers, dict):
                    key = HEADER
                    existing = {str(value).lower() for value in headers}
                    while key.lower() in existing:
                        key = HEADER + "-" + secrets.token_hex(8)
                    token = secrets.token_hex(32)
                    while token in self.tokens:
                        token = secrets.token_hex(32)
                    while len(owner.tokens) >= 64:
                        self.tokens.pop(owner.tokens.pop(0), None)
                    owner.tokens.append(token)
                    self.tokens[token] = (owner, key.lower(), (base_url, api_mode))
                    updated = {**request, "extra_headers": {**headers, key: token}}
        return next_call(updated)

    def tool_execution(self, tool_name="", args=None, next_call=None, *, session_id="",
                       task_id="", turn_id="", **kwargs):
        with self.lock:
            owner = self.owners.get((session_id, task_id))
            if (owner is None or owner.turn_id != turn_id or not self._active(owner)
                    or tool_name != owner.spec.schema["name"]):
                owner = None
        try:
            return next_call(args)
        finally:
            if owner is not None:
                with self.lock:
                    owner.attempted = True
                    self._trace("strict_prepared_attempt_finished", owner)

    def _lookup(self, body, handle):
        if not isinstance(body, dict) or not isinstance(body.get("extra_headers"), dict):
            return None
        matches = []
        for key, token in body["extra_headers"].items():
            binding = self.tokens.get(token) if isinstance(token, str) else None
            if binding is not None and binding[1] == str(key).lower():
                matches.append((token, binding))
        if len(matches) != 1:
            return None
        token, (owner, _, endpoint) = matches[0]
        metadata = handle.metadata
        if (not self._active(owner) or handle.name != "hermes.logical_llm_call"
                or not isinstance(metadata, dict) or metadata.get("hermes.relay.schema_version") != SCHEMA
                or metadata.get("hermes.call_role") != "primary"
                or not isinstance(metadata.get("hermes.relay.runtime_instance"), str)
                or not metadata["hermes.relay.runtime_instance"]
                or not isinstance(handle.parent_uuid, str) or not handle.parent_uuid):
            return None
        native = (metadata["hermes.relay.runtime_instance"], handle.parent_uuid)
        if (owner.native not in (None, native) or (native in self.parents and self.parents[native] is not owner)
                or owner.endpoint not in (None, endpoint)):
            return None
        self.tokens.pop(token, None)  # A normal request token is single use.
        owner.native, owner.endpoint = native, endpoint
        self.parents[native] = owner
        return owner

    @staticmethod
    def _desired(body, owner):
        extra = body.get("extra_body", {})
        if body.get("model") != MODEL or not isinstance(extra, dict):
            raise StrictPreparedError("Strict Incise prepared request model or extra body is invalid.")
        if body.get("tool_choice") not in (None, "auto") or "tool_choice" in extra:
            raise StrictPreparedError("Strict Incise prepared calls conflict with caller tool choice.")
        for part in (body, extra):
            if any(key in part for key in ("grammar", "grammar_lazy", "json_schema", "response_format",
                                          "grammar_triggers", "preserved_tokens")):
                raise StrictPreparedError("Strict Incise prepared calls conflict with caller output constraints.")
            if (part.get("stop") or part.get("logit_bias")
                    or ("n" in part and (type(part["n"]) is not int or part["n"] != 1))
                    or ("parallel_tool_calls" in part and part["parallel_tool_calls"] is not False)):
                raise StrictPreparedError("Strict Incise prepared calls require single nonparallel output without stops or bias.")
            if "chat_template_kwargs" in part:
                template = part["chat_template_kwargs"]
                if (not isinstance(template, dict) or template.get("enable_thinking") is not False
                        or ("incise_tool_only" in template and template["incise_tool_only"] is not True)):
                    raise StrictPreparedError("Strict Incise prepared calls require thinking disabled without a strict-mode conflict.")
        templates = [part["chat_template_kwargs"] for part in (body, extra)
                     if "chat_template_kwargs" in part]
        budgets = [part[key] for part in (body, extra) for key in ("max_tokens", "max_completion_tokens") if key in part]
        if (not templates or not any(part.get("parallel_tool_calls") is False for part in (body, extra))
                or not budgets or any(type(value) is not int or value < 128 for value in budgets)):
            raise StrictPreparedError("Strict Incise prepared calls require explicit thinking/parallel settings and sufficient token budget.")
        tools = body.get("tools")
        if not isinstance(tools, list):
            raise StrictPreparedError("Strict Incise prepared calls require the advertised tools.")
        functions = [tool.get("function", {}) for tool in tools if isinstance(tool, dict) and tool.get("type") == "function"]
        if any(not isinstance(tool, dict) or not isinstance(tool.get("name"), str) for tool in functions):
            raise StrictPreparedError("Strict Incise prepared calls require valid named function declarations.")
        names = {tool.get("name") for tool in functions}
        selected = [tool for tool in functions if tool.get("name") == owner.spec.schema["name"]]
        if (not getattr(owner.state, "ordinary_coding", False) or not {"read_file", "terminal"}.issubset(names)
                or len(selected) != 1 or selected[0].get("parameters") != owner.spec.schema["parameters"]
                or not empty_schema(selected[0].get("parameters"))):
            raise StrictPreparedError("Strict Incise prepared calls require one current closed empty action and ordinary tools.")
        desired = copy.deepcopy(body)
        desired["tool_choice"] = {"type": "function", "function": {"name": owner.spec.schema["name"]}}
        for part in (desired, desired.get("extra_body", {})):
            if "chat_template_kwargs" in part:
                part["chat_template_kwargs"] = {**part["chat_template_kwargs"], "incise_tool_only": True}
        return desired

    def intercept(self, operation, request, annotated):
        # Recognized strict-request failures MUST propagate inside the provider
        # chain. Never catch them and continue with unconstrained generation.
        with self.lock:
            if self.closed or not enabled():
                return self.relay.LLMRequestInterceptOutcome(request, annotated)
            owner = self._lookup(request.content, self.relay.scope.get_handle())
            if owner is None:
                return self.relay.LLMRequestInterceptOutcome(request, annotated)
            if operation != "openai.chat_completions" or annotated is None:
                raise StrictPreparedError("Strict Incise prepared calls require annotated Chat Completions.")
            desired = self._desired(request.content, owner)
            codec = self.relay.codecs.OpenAIChatCodec()
            baseline = codec.decode(request)
            fields = ("messages", "instructions", "model", "params", "tools", "tool_choice", "api_specific", "extra")
            if any(getattr(baseline, key) != getattr(annotated, key) for key in fields):
                raise StrictPreparedError("Another interceptor changed the strict Incise request view.")
            endpoint = owner.endpoint
        self.verifier.verify(*endpoint)
        with self.lock:
            if not self._active(owner):
                return self.relay.LLMRequestInterceptOutcome(request, annotated)
            selected = codec.decode(self.relay.LLMRequest(request.headers, desired))
            values = {key: getattr(annotated, key) for key in fields if key != "messages"}
            values.update(tool_choice=selected.tool_choice, extra=copy.deepcopy(selected.extra))
            updated = self.relay.AnnotatedLLMRequest(annotated.messages, **values)
            self._trace("strict_prepared_request_constrained", owner)
            return self.relay.LLMRequestInterceptOutcome(request, updated)

    def end(self, *, session_id="", **kwargs):
        with self.lock:
            for key in list(self.owners):
                if key[0] == session_id:
                    self._drop(key)

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            for key in list(self.owners):
                self._drop(key)
            if self.relay is not None:
                self.relay.intercepts.deregister_llm_request(self.name)


def attach(ctx, adapter):
    if not enabled() or not callable(getattr(ctx, "on_unload", None)):
        if os.environ.get("INCISE_HERMES_TOOL_ONLY") == "1" and not enabled():
            LOG.error("Strict Incise prepared calls require an explicit supported NeMo Relay configuration.")
        return None
    relay = PreparedCallRelay(adapter)
    ctx.register_hook("pre_llm_call", relay.begin)
    ctx.register_hook("on_session_end", relay.end)
    ctx.register_middleware("llm_execution", relay.llm_execution)
    ctx.register_middleware("tool_execution", relay.tool_execution)
    ctx.on_unload(relay.close)
    return relay
