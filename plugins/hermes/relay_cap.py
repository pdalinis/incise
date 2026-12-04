"""Optional public Relay decoding constraint for an owned incomplete read turn.

This module never supplies a provider response. It constrains actual generation
to a report derived from returned native observations. NeMo is imported only
when explicitly enabled; ordinary Incise installations need no extra package.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
import json
import logging
import os
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit

LOG = logging.getLogger(__name__)
HEADER = "X-Incise-Cap-Owner"
SCHEMA = "hermes.relay.runtime.v1"
MODEL = "sensenova-loop-9b-q8"


def enabled():
    return (os.environ.get("INCISE_HERMES_VERIFIED_CAP_REPORT") == "1"
            and bool(os.environ.get("HERMES_NEMO_RELAY_PLUGINS_TOML")))


def local_chat(base_url, api_mode):
    if api_mode != "chat_completions" or not isinstance(base_url, str):
        return False
    try:
        value = urlsplit(base_url)
        return (value.scheme == "http" and value.hostname in {"127.0.0.1", "localhost", "::1"}
                and value.username is None and value.password is None
                and not value.query and not value.fragment and value.path.rstrip("/") == "/v1")
    except ValueError:
        return False


def compatible_request(request):
    if not isinstance(request, dict) or request.get("model") != MODEL:
        return False
    extra = request.get("extra_body", {})
    if not isinstance(extra, dict):
        return False
    if request.get("tool_choice", "auto") not in ("auto", "none") or "tool_choice" in extra:
        return False
    if any(key in part for part in (request, extra) for key in (
            "grammar", "json_schema", "response_format", "grammar_lazy",
            "grammar_triggers", "preserved_tokens")):
        return False
    for part in (request, extra):
        if (part.get("stop") or part.get("logit_bias")
                or ("n" in part and (type(part["n"]) is not int or part["n"] != 1))
                or ("parallel_tool_calls" in part and part["parallel_tool_calls"] is not False)):
            return False
        if "chat_template_kwargs" in part:
            template = part["chat_template_kwargs"]
            if (not isinstance(template, dict) or template.get("enable_thinking") is not False
                    or template.get("incise_tool_only")):
                return False
    return (any(part.get("parallel_tool_calls") is False for part in (request, extra))
            and any(isinstance(part.get("chat_template_kwargs"), dict)
                    and part["chat_template_kwargs"].get("enable_thinking") is False
                    for part in (request, extra)))


def literal_report(progress, sources):
    """Use owned per-call observations, without reading or inferring source values."""
    if (progress is None or progress.disabled or len(sources) != 2
            or len(set(sources)) != 2 or not set(sources).issubset(progress.targets.values())
            or not progress.observations):
        return None
    reads, commands = [], []
    for event in progress.observations:
        if event.get("tool") == "read_file":
            if event.get("path") in sources:
                return None
            reads.append(copy.deepcopy(event))
        elif event.get("tool") == "terminal" and event.get("command") == "pwd":
            commands.append(copy.deepcopy(event))
        else:
            return None
    if not any(event.get("status") == "returned" for event in reads):
        return None
    report = {"status": "incomplete",
              "observation_scope": "Returned calls this turn; read coverage is per call, not a merged snapshot.",
              "observed_file_reads": reads, "observed_commands": commands,
              "unread_answer_sources": list(sources),
              "requested_answers": {"status": "not_established",
                  "reason": "No read_file result for either requested answer source this turn."}}
    try:
        text = json.dumps(report, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        return None
    return text if len(text.encode("ascii")) <= 2048 else None


@dataclass(eq=False)
class Owner:
    key: tuple
    turn_id: str
    state: object
    sources: tuple
    endpoint: object = None
    native: object = None
    invalid: bool = False
    in_flight: int = 0
    returned_calls: int = 0
    tokens: list = field(default_factory=list)


class CapReportRelay:
    def __init__(self, adapter):
        self.adapter = adapter
        self.lock = threading.RLock()
        self.owners = {}
        self.tokens = {}
        self.parents = {}
        self.relay = None
        self.closed = False
        self.name = "incise-verified-cap-" + secrets.token_hex(16)

    @staticmethod
    def _trace(event, owner, native):
        path = os.environ.get("INCISE_HERMES_TRACE")
        if not path:
            return
        value = {"event": event, "session_id": owner.key[0], "task_id": owner.key[1],
                 "turn_id": owner.turn_id, "native_runtime": native[0], "native_parent": native[1]}
        try:
            with open(path, "a", encoding="utf-8") as stream:
                stream.write(json.dumps(value, separators=(",", ":")) + "\n")
        except OSError:
            LOG.debug("Cap report trace unavailable", exc_info=True)

    def _drop(self, key):
        owner = self.owners.pop(key, None)
        if owner is not None:
            for token in owner.tokens:
                self.tokens.pop(token, None)
            if owner.native is not None and self.parents.get(owner.native) is owner:
                self.parents.pop(owner.native, None)

    def _current(self, owner):
        with self.adapter._lock:
            return (not self.closed and enabled() and self.adapter._sense_nova(MODEL)
                    and self.owners.get(owner.key) is owner and not owner.invalid
                    and self.adapter._states.get(owner.key) is owner.state
                    and owner.state.turn_id == owner.turn_id)

    def _owner(self, session_id, task_id, turn_id):
        owner = self.owners.get((session_id, task_id))
        return owner if owner is not None and owner.turn_id == turn_id and self._current(owner) else None

    def begin(self, *, session_id="", task_id="", turn_id="", model="", user_message="", **kwargs):
        from .safe_routed import requested_answer_scope
        with self.lock:
            key = (session_id, task_id)
            self._drop(key)
            if (self.closed or not enabled() or not self.adapter._sense_nova(model)
                    or not all(isinstance(x, str) and x for x in (*key, turn_id))):
                return
            with self.adapter._lock:
                state = self.adapter._states.get(key)
                if (state is None or state.turn_id != turn_id or state.read_progress is None
                        or state.policy is None or state.policy.kind not in {"read-only", "inspection"}):
                    return
                answer = requested_answer_scope(user_message, state.read_progress.cwd, state.policy)
            if answer is None:
                return
            if self.relay is None:
                try:
                    import nemo_relay as relay
                    relay.intercepts.register_llm_request(self.name, 10, False, self.intercept)
                    self.relay = relay
                except (ImportError, AttributeError, RuntimeError):
                    LOG.debug("Public Relay cap registration unavailable", exc_info=True)
                    return
            while len(self.owners) >= 256:
                self._drop(next(iter(self.owners)))
            self.owners[key] = Owner(key, turn_id, state, tuple(answer["answer_source_files"]))

    def llm_execution(self, *, request, next_call, session_id="", task_id="", turn_id="",
                      model="", base_url=None, api_mode=None, api_request_id="", **kwargs):
        updated = request
        with self.lock:
            owner = self._owner(session_id, task_id, turn_id)
            if owner is not None:
                headers = request.get("extra_headers", {}) if isinstance(request, dict) else None
                if (model != MODEL or not local_chat(base_url, api_mode)
                        or not compatible_request(request) or not isinstance(api_request_id, str)
                        or not api_request_id or not isinstance(headers, dict)
                        or any(str(key).lower() == HEADER.lower() for key in headers)
                        or owner.endpoint not in (None, (base_url, api_mode))):
                    owner.invalid = True
                else:
                    owner.endpoint = (base_url, api_mode)
                    token = secrets.token_hex(32)
                    while len(owner.tokens) >= 64:
                        self.tokens.pop(owner.tokens.pop(0), None)
                    owner.tokens.append(token)
                    self.tokens[token] = owner
                    updated = {**request, "extra_headers": {**headers, HEADER: token}}
        return next_call(updated)

    def tool_execution(self, tool_name="", args=None, next_call=None, *, session_id="",
                       task_id="", turn_id="", **kwargs):
        with self.lock:
            owner = self._owner(session_id, task_id, turn_id)
            if owner is not None:
                safe = isinstance(args, dict) and tool_name == "terminal" and args.get("command") == "pwd"
                if isinstance(args, dict) and tool_name == "read_file" and isinstance(args.get("path"), str):
                    try:
                        progress = owner.state.read_progress
                        path = os.path.normcase(str((Path(progress.cwd) / args["path"]).resolve()))
                        safe = path in progress.targets
                    except (OSError, ValueError, RuntimeError):
                        safe = False
                owner.invalid = owner.invalid or not safe
                owner.in_flight += 1
        try:
            return next_call(args)
        except BaseException:
            if owner is not None:
                with self.lock:
                    owner.invalid = True
            raise
        finally:
            if owner is not None:
                with self.lock:
                    owner.in_flight -= 1
                    owner.returned_calls += 1

    def _observe(self, handle, body):
        metadata = handle.metadata
        if (handle.name != "hermes.logical_llm_call" or not isinstance(metadata, dict)
                or metadata.get("hermes.relay.schema_version") != SCHEMA
                or not isinstance(metadata.get("hermes.relay.runtime_instance"), str)
                or not metadata["hermes.relay.runtime_instance"]
                or not isinstance(handle.parent_uuid, str) or not handle.parent_uuid):
            return None, None
        native = (metadata["hermes.relay.runtime_instance"], handle.parent_uuid)
        role = metadata.get("hermes.call_role")
        if role == "primary":
            headers = body.get("extra_headers")
            token = headers.get(HEADER) if isinstance(headers, dict) else None
            owner = self.tokens.get(token) if isinstance(token, str) else None
            if owner is not None and not compatible_request(body):
                owner.invalid = True
            if (owner is None or not self._current(owner) or not compatible_request(body)
                    or owner.native not in (None, native)
                    or (native in self.parents and self.parents[native] is not owner)):
                return None, role
            owner.native = native
            self.parents[native] = owner
            self._trace("cap-report-bound", owner, native)
        elif role == "iteration_summary":
            owner = self.parents.get(native)
            if owner is None or not self._current(owner):
                return None, role
        else:
            return None, role
        return owner, role

    def intercept(self, operation, request, annotated):
        # An optional observer failing closed must not break the native request.
        try:
            with self.lock:
                if self.closed or operation != "openai.chat_completions" or not enabled():
                    return self._outcome(request, annotated)
                owner, role = self._observe(self.relay.scope.get_handle(), request.content)
                if (owner is None or role != "iteration_summary" or annotated is None
                        or not compatible_request(request.content) or owner.endpoint is None
                        or owner.in_flight):
                    return self._outcome(request, annotated)
                with self.adapter._lock:
                    progress = owner.state.read_progress
                    if len(progress.observations) != owner.returned_calls:
                        return self._outcome(request, annotated)
                    text = literal_report(progress, owner.sources)
                if text is None:
                    return self._outcome(request, annotated)
                body_extra = request.content.get("extra_body", {})
                budgets = [part[key] for part in (request.content, body_extra)
                           for key in ("max_tokens", "max_completion_tokens") if key in part]
                if not budgets or any(type(n) is not int or n < len(text) + 1 for n in budgets):
                    return self._outcome(request, annotated)
                baseline = self.relay.codecs.OpenAIChatCodec().decode(request)
                fields = ("messages", "instructions", "model", "params", "tools",
                          "tool_choice", "api_specific", "extra")
                if any(getattr(baseline, key) != getattr(annotated, key) for key in fields):
                    return self._outcome(request, annotated)
                extra = copy.deepcopy(annotated.extra)
                if not isinstance(extra, dict) or not isinstance(extra.get("extra_body", {}), dict):
                    return self._outcome(request, annotated)
                extra["extra_body"] = {**extra.get("extra_body", {}),
                    "grammar": "root ::= " + json.dumps(text, ensure_ascii=True) + "\n", "grammar_lazy": False}
                # Construct a new public view atomically. A constructor refusal
                # leaves the caller's existing annotated request untouched.
                fields = {key: getattr(annotated, key) for key in fields if key != "messages"}
                fields.update(extra=extra, tool_choice="none")
                updated = self.relay.AnnotatedLLMRequest(annotated.messages, **fields)
                self._trace("cap-report-constraint", owner, owner.native)
                return self._outcome(request, updated)
        except Exception:
            LOG.debug("Public Relay cap report declined", exc_info=True)
        return self._outcome(request, annotated)

    def _outcome(self, request, annotated):
        return self.relay.LLMRequestInterceptOutcome(request, annotated)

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
        return None
    relay = CapReportRelay(adapter)
    ctx.register_hook("pre_llm_call", relay.begin)
    ctx.register_hook("on_session_end", relay.end)
    ctx.register_middleware("llm_execution", relay.llm_execution)
    ctx.register_middleware("tool_execution", relay.tool_execution)
    ctx.on_unload(relay.close)
    return relay
