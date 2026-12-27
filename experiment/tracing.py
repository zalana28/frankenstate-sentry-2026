"""Minimal, opt-in SDK 3.x Sentry adapter for synthetic FrankenState cases.

No DSN means no SDK initialization and no network telemetry. A trace_id
identifies an SDK-created trace, not a confirmed server-side receipt.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager, nullcontext
import importlib
from importlib import metadata
import math
import os
import re
from threading import Lock
from uuid import uuid4

_AGENT = "FrankenState"
_PIPELINE = "frankenstate-lab"
_META_PREFIXES = ("frankenstate.", "app.", "case.", "tool.", "model.")
_SAFE_ID = re.compile(r"[a-zA-Z0-9_.:/+-]{1,128}")
_FORBIDDEN_KEY = re.compile(r"(prompt|message|content|argument|secret|password|credential|dsn|url|api.?key|authorization|raw|payload)", re.IGNORECASE)
_INIT_LOCK = Lock()
_INITIALIZED_SDK = None
_INITIALIZED_DSN = None


def _sanitize_span(span, hint):
    # The SDK emits common process/thread attributes even for manual spans.
    # Remove non-lab details before shipping the serialized span; preserve
    # SDK identity, timing and segment identifiers needed for trace grouping.
    attrs = span.get("attributes") or {}
    for key in ("process.command_args", "thread.id", "thread.name",
                "server.address", "server.name"):
        attrs.pop(key, None)
    span["attributes"] = attrs
    return span


def _safe_id(value, what):
    if not isinstance(value, str) or not _SAFE_ID.fullmatch(value):
        raise ValueError(f"{what} must be a short non-sensitive identifier")
    return value


def _metadata_value(key, value):
    if not isinstance(key, str) or not key.startswith(_META_PREFIXES) or _FORBIDDEN_KEY.search(key):
        raise ValueError("only sanitized synthetic metadata attributes are allowed")
    _safe_id(key, "metadata key")
    if isinstance(value, str):
        return _safe_id(value, "metadata categorical value")
    if type(value) in (bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if value is None:
        return None
    raise ValueError("metadata values must be primitive; never pass unfiltered content")


def _sdk3(dsn):
    global _INITIALIZED_SDK, _INITIALIZED_DSN
    with _INIT_LOCK:
        if _INITIALIZED_SDK is not None:
            if dsn != _INITIALIZED_DSN:
                raise RuntimeError("Telemetry destination changed; start a fresh process")
            return _INITIALIZED_SDK
        try:
            version = metadata.version("sentry-sdk")
            if version.split(".", 1)[0] != "3":
                raise ValueError("unsupported SDK major")
            sdk = importlib.import_module("sentry_sdk")
            sdk.init(
                dsn=dsn,
                traces_sample_rate=1.0,
                environment="frankenstate-lab",
                release="frankenstate@0.1.0",
                default_integrations=False,
                auto_enabling_integrations=False,
                # SDK 3 removed send_default_pii; disable automatic inputs
                # through data_collection and never add raw fields manually.
                auto_session_tracking=False,
                spotlight=False,
                trace_propagation_targets=[],
                server_name="frankenstate-lab",
                data_collection={"gen_ai": {"inputs": False, "outputs": False}},
                before_send_span=_sanitize_span,
                # Only the explicit manual spans are collected. No error-event
                # snapshots containing model arguments or local variables.
                before_send=lambda event, hint: None,
            )
        except Exception:
            # Do not echo exceptions or DSNs (they may contain a credential).
            raise RuntimeError("Sentry initialization failed; install sentry-sdk>=3,<4 and check the project configuration") from None
        _INITIALIZED_SDK, _INITIALIZED_DSN = sdk, dsn
        return sdk


class SpanHandle:
    def __init__(self, span=None, *, kind):
        self._span = span
        self.kind = kind
        self.attributes = {}
        self.error_type = None

    def _record(self, name, value):
        if value is not None:
            self.attributes[name] = value
            if self._span is not None:
                self._span.set_attribute(name, value)

    def set_attribute(self, name, value):
        self._record(name, _metadata_value(name, value))

    def mark_error(self, error_type):
        error_type = _safe_id(error_type, "error category")
        self.error_type = error_type
        self._record("error.type", error_type)
        if self._span is not None:
            self._span.status = "error"

    def set_usage(self, *, input_tokens=None, output_tokens=None, response_model=None):
        """Record caller-measured usage, never estimate missing counts."""
        if self.kind != "chat":
            raise ValueError("usage belongs only on a concrete model call")
        if response_model is not None:
            self._record("gen_ai.response.model", _safe_id(response_model, "returned model"))
        for attr, value in (("gen_ai.usage.input_tokens", input_tokens), ("gen_ai.usage.output_tokens", output_tokens)):
            if value is not None:
                if type(value) is not int or value < 0:
                    raise ValueError("token count must be a nonnegative integer")
                self._record(attr, value)
        if input_tokens is not None and output_tokens is not None:
            self._record("gen_ai.usage.total_tokens", input_tokens + output_tokens)


class TraceSession:
    """One run / one root trace, with sibling model and tool spans.

    Usage:
        with TraceSession("case-001", "baseline") as trace:
            with trace.model("qwen3:4b") as call:
                # call the model; pass its actual usage here
                call.set_usage(input_tokens=prompt_count, output_tokens=completion_count)
            with trace.tool("read_snapshot") as tool:
                tool.set_attribute("frankenstate.revision", 3)

    Without SENTRY_DSN, trace_id remains None. With it, export_status is
    "sdk_flush_unconfirmed" after a flush; server receipt must be verified
    separately. A flush error is visible as export_error.
    """
    def __init__(self, case_id, policy):
        self.case_id = _safe_id(case_id, "case identifier")
        self.policy = _safe_id(policy, "policy")
        self.trace_id = None
        self.export_status = "disabled_no_dsn"
        self.export_error = None
        self.conversation_id = uuid4().hex
        self._sdk = None
        self._stack = None
        self._entered = False
        self._root = SpanHandle(kind="invoke_agent")
        self._child_active = False

    @property
    def enabled(self):
        return self._sdk is not None

    @property
    def root(self):
        return self._root

    @property
    def span(self):
        return self._root

    def _attrs(self, operation):
        return {
            "sentry.op": f"gen_ai.{operation}",
            "gen_ai.operation.name": operation,
            "gen_ai.agent.name": _AGENT,
            "gen_ai.pipeline.name": _PIPELINE,
            "gen_ai.conversation.id": self.conversation_id,
            "frankenstate.case_id": self.case_id,
            "frankenstate.policy": self.policy,
        }

    def __enter__(self):
        if self._entered:
            raise RuntimeError("TraceSession is single-use")
        self._entered = True
        dsn = os.environ.get("SENTRY_DSN", "").strip()
        if not dsn:
            return self
        try:
            self._sdk = _sdk3(dsn)
            self._stack = ExitStack()
            scope = self._stack.enter_context(self._sdk.new_scope())
            scope.set_attribute("gen_ai.conversation.id", self.conversation_id)
            self._sdk.new_trace()
            span = self._stack.enter_context(
                self._sdk.start_span(name=f"invoke_agent {_AGENT}", attributes=self._attrs("invoke_agent"))
            )
            self._root = SpanHandle(span, kind="invoke_agent")
            trace_id = getattr(span, "trace_id", None)
            if not isinstance(trace_id, str) or not re.fullmatch(r"[0-9a-f]{32}", trace_id):
                raise RuntimeError("No valid trace identifier")
            self.trace_id = trace_id
            self.export_status = "sdk_trace_created_unconfirmed"
        except Exception:
            if self._stack is not None:
                self._stack.close()
            self.export_status = "initialization_failed"
            self.export_error = "SentryInitializationError"
            self.trace_id = None
            raise RuntimeError("Sentry trace setup failed; no trace receipt established") from None
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self._root.mark_error(exc_type.__name__)
        if self._stack is not None:
            try:
                self._stack.__exit__(exc_type, exc, tb)
            except Exception:
                self.export_error = "SpanCloseError"
            try:
                self._sdk.flush(timeout=5)
            except Exception:
                self.export_status = "sdk_flush_failed"
                self.export_error = "SentryFlushError"
            else:
                self.export_status = ("sdk_close_failed" if self.export_error else "sdk_flush_unconfirmed")
        return False

    def agent(self):
        """Compatibility shim: this session already owns the single root span."""
        if not self._entered:
            raise RuntimeError("enter TraceSession first")
        return nullcontext(self._root)

    def set_attribute(self, name, value):
        self._root.set_attribute(name, value)

    def mark_error(self, error_type):
        self._root.mark_error(error_type)

    @contextmanager
    def _child(self, kind, name, attrs, metadata_attrs=None):
        if not self._entered:
            raise RuntimeError("enter TraceSession first")
        if self._child_active:
            raise RuntimeError("close the current model/tool span before opening another sibling")
        custom = {}
        for key, value in (metadata_attrs or {}).items():
            value = _metadata_value(key, value)
            if value is not None:
                custom[key] = value
        self._child_active = True
        try:
            cm = self._sdk.start_span(name=name, attributes={**self._attrs(kind), **attrs, **custom}) if self._sdk is not None else nullcontext(None)
            with cm as span:
                record = SpanHandle(span, kind=kind)
                record.attributes.update(custom)
                try:
                    yield record
                except Exception as exc:
                    record.mark_error(type(exc).__name__)
                    raise
        finally:
            self._child_active = False

    def model(self, model_name, provider="ollama", attrs=None):
        model_name = _safe_id(model_name, "requested model")
        provider = _safe_id(provider, "model provider")
        return self._child("chat", f"chat {model_name}", {
            "gen_ai.provider.name": provider,
            "gen_ai.request.model": model_name,
        }, attrs)

    def tool(self, name, attrs=None):
        name = _safe_id(name, "tool name")
        return self._child("execute_tool", f"execute_tool {name}", {"gen_ai.tool.name": name}, attrs)

    model_call = model
    tool_call = tool

