"""Manual Sentry 3.1 spans for the synthetic Sentinel CLI. No SDK needed in off mode."""
from __future__ import annotations

import json
import os
import re
from threading import Condition
from contextlib import contextmanager, nullcontext

_F = "frankenstate."
_MODEL = "qwen2.5-1.5b-instruct"
_TOKENS = {f"gen_ai.usage.{key}_tokens" for key in ("input", "output", "total")}
_ID = re.compile(r"S-0(?:[1-9][0-9]|0[1-9])")
_LABEL = re.compile(r"[a-z0-9][a-z0-9_.-]{0,47}")
_OPS = {"frankenstate.verify", "frankenstate.audit", "db.transaction",
        "gen_ai.chat", "gen_ai.execute_tool"}
_CHOICES = {
    "risk": {"unknown", "conflict", "supported"},
    "guard_reason": {"verified", "proposal_defer", "proposal_review", "missing_proof",
                     "stale_revision", "ineligible"},
    "phase": {"verify", "guard", "audit"},
    "read_field": {"stock", "approved", "approval"},
    **{k: {"recommend", "defer", "review"} for k in ("proposal", "final", "verification")},
}
_SUMMARY = "Sentinel verification completed"
_FAILURE = "Sentinel verification failed"


def _check(key, value, op):
    """Validate keys as well as values. Never interpolate rejected data into errors."""
    field = key.removeprefix(_F) if isinstance(key, str) and key.startswith(_F) else ""
    if field in _CHOICES:
        valid = type(value) is str and value in _CHOICES[field]
    elif field in {"scenario", "run_id"}:
        valid = type(value) is str and _LABEL.fullmatch(value)
    elif field == "request_id":
        valid = type(value) is str and _ID.fullmatch(value)
    elif field in {"receipt_ok", "changed"}:
        valid = type(value) is bool
    elif field in {"reads", "observed_revision", "verified_revision", "commit_revision", "tool_value"}:
        valid = (type(value) is int and 0 <= value <= 2**31 - 1) or (
            field == "tool_value" and type(value) is bool)
    elif op == "gen_ai.chat" and key in _TOKENS:
        valid = type(value) is int and 0 <= value <= 2**31 - 1
    elif op == "gen_ai.chat" and key == "gen_ai.request.model":
        valid = type(value) is str and value == _MODEL
    else:
        valid = False
    if not valid:
        raise ValueError("Unsupported Sentinel attribute or value")


class _Span:
    def __init__(self, raw, attributes):
        self._raw = raw
        self._attributes = attributes

    def set_attribute(self, key, value):
        if value is None:  # Missing observations and usage must stay absent.
            return
        _check(key, value, self._attributes["sentry.op"])
        self._attributes[key] = value
        if self._raw is not None:
            self._raw.set_attribute(key, value)


class _Run:
    def __init__(self, telemetry, root, base):
        self._telemetry = telemetry
        self._root = root
        self._base = base
        self.trace_id = root._raw.trace_id if root._raw else None
        self._finished = False

    @contextmanager
    def step(self, op, name, attrs=None):
        if self._finished or op not in _OPS or not _LABEL.fullmatch(name):
            raise ValueError("Unsupported Sentinel step or closed run")
        extra = {}
        if op == "gen_ai.chat":
            if self._base[_F + "source"] != "live" or name != _MODEL:
                raise ValueError("Only instrument a real local model call")
            extra = {"gen_ai.operation.name": "chat", "gen_ai.request.model": name,
                     "gen_ai.provider.name": "llama.cpp"}
            name = "chat " + name
        elif op == "gen_ai.execute_tool":
            extra = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name}
            name = "execute_tool " + name
        with self._telemetry._span(op, name, {**self._base, **extra}) as span:
            for key, value in (attrs or {}).items():
                span.set_attribute(key, value)
            yield span

    def finish(self, attrs):
        if self._finished:
            raise RuntimeError("Sentinel run already finished")
        for key, value in attrs.items():
            self._root.set_attribute(key, value)
        self._finished = True


class Telemetry:
    """One sequential CLI batch. Destination (mode) is independent of execution (source)."""

    def __init__(self, mode="off"):
        if mode not in {"off", "memory", "live"}:
            raise ValueError("Expected off, memory or live")
        self.mode = mode
        self.spans, self.logs, self._ids = [], [], []
        self._active = {}
        self.index, self.http = [], []
        self.envelopes = []
        self._sent = Condition()
        self._counts = {"spans": 0, "logs": 0}
        self._receipt = None
        self._running = False
        if mode == "off":
            return
        dsn = "https://offline@example.invalid/1"
        if mode == "live":
            dsn = os.environ.get("SENTRY_DSN", "").strip()
            if not dsn:
                raise RuntimeError("Explicit live telemetry requires SENTRY_DSN")
        try:
            import sentry_sdk as sdk
            from sentry_sdk import logger
            from sentry_sdk.scope import use_isolation_scope, use_scope
        except ImportError:
            raise RuntimeError("Install sentry-sdk==3.1.0 to enable telemetry") from None

        from sentry_sdk.transport import HttpTransport

        # The 3.1 SDK restores the original span when before_send_span returns None.
        # Discard spans from unrelated instrumentation before that callback.
        if sdk.VERSION != "3.1.0":
            raise RuntimeError("Revalidate manual span filtering before changing SDK version")

        class ManualClient(sdk.Client):
            def _capture_span(client, span, scope):
                if span is not None and span.span_id in self._active:
                    super()._capture_span(span,scope)

        class ReceiptTransport(HttpTransport):
            def capture_envelope(transport, envelope):
                self._observe(envelope)
                super().capture_envelope(envelope)

            def _request(transport, *args, **kwargs):
                try:
                    response = super()._request(*args, **kwargs)
                except Exception as error:
                    self.http.append(type(error).__name__)
                    raise
                self.http.append(response.status)
                return response

        class MemoryTransport(sdk.Transport):
            def capture_envelope(_, envelope):
                self._observe(envelope)
                for item in envelope.items:
                    target = {"span": self.spans, "log": self.logs}[item.type]
                    target.extend(json.loads(item.get_bytes())["items"])

        self._identity = {"sentry.environment": "sentinel-lab", "sentry.release": "sentinel@1.0",
                          "sentry.sdk.name": "sentry.python", "sentry.sdk.version": sdk.VERSION}
        self._sdk, self._logger = sdk, logger
        self._use_isolation, self._use_scope = use_isolation_scope, use_scope
        try:
            self._client = ManualClient(
                dsn=dsn, transport=MemoryTransport if mode == "memory" else ReceiptTransport,
                release=self._identity["sentry.release"], environment=self._identity["sentry.environment"],
                server_name="sentinel-lab",
                traces_sample_rate=1.0, trace_propagation_targets=[], debug=False,
                default_integrations=False, auto_enabling_integrations=False,
                spotlight=False, auto_session_tracking=False, send_client_reports=False,
                enable_backpressure_handling=False, attach_stacktrace=False,
                data_collection={"gen_ai": {"inputs": False, "outputs": False}},
                before_send=lambda *_: None, before_send_metric=lambda *_: None,
                before_send_span=self._clean_span, before_send_log=self._clean_log,
            )
        except Exception:
            raise RuntimeError("Sentry setup failed. Check the SDK and project settings") from None

    def _observe(self, envelope):
        """Record IDs and a context check only. Never persist the header or DSN."""
        for item in envelope.items:
            if item.type != "span":
                continue
            batch = json.loads(item.get_bytes())["items"]
            dsc = envelope.headers.get("trace") or {}
            valid = bool(dsc.get("public_key")) and all(
                row["trace_id"] == dsc.get("trace_id") for row in batch)
            with self._sent:
                self.envelopes.append(dict(trace=batch[0]["trace_id"],
                                           ids=[row["span_id"] for row in batch],
                                           contains_root=any(row["is_segment"] for row in batch),
                                           context_present=valid))
                self._sent.notify_all()

    def wait_for_early_reads(self, trace_id, timeout=12):
        """Diagnostic only. Wait for the real SDK worker to serialize the read pair."""
        with self._sent:
            return self._sent.wait_for(lambda: any(
                e["trace"] == trace_id and not e["contains_root"] and len(e["ids"]) == 2
                for e in self.envelopes), timeout)

    def _clean_span(self, row, hint):
        # The SDK adds command arguments, thread details and ambient scope data.
        # Rebuild from the current manual span, never merge inherited attributes.
        if row["span_id"] not in self._active:
            return {**row,"name":"redacted","attributes":{}}
        name, attrs = self._active[row["span_id"]]
        root_id, (root_name, _) = next(iter(self._active.items()))
        row["name"] = name
        row["attributes"] = {"sentry.origin": "manual", "sentry.segment.id": root_id,
                             "sentry.segment.name": root_name, "sentry.trace_lifecycle": "stream"}
        if row["is_segment"]:
            row["attributes"].update({"sentry.platform": "python", "sentry.segment.name.source": "custom"})
        self.index.append(dict(trace=row["trace_id"], id=row["span_id"], parent_span=row.get("parent_span_id"),
                               op=attrs["sentry.op"], name=name, case=attrs[_F + "case_id"],
                               attributes={k:v for k,v in attrs.items() if k.startswith((_F,"gen_ai."))}))
        row["attributes"].update(self._identity)
        row["attributes"].update(attrs)
        self._counts["spans"] += 1
        return row

    def _clean_log(self, row, hint):
        if row["span_id"] not in self._active or row["body"] not in {_SUMMARY, _FAILURE}:
            return None
        _, attrs = self._active[row["span_id"]]
        row["attributes"] = {k: v for k, v in attrs.items() if k.startswith(_F)}
        row["attributes"].update(self._identity)
        self._counts["logs"] += 1
        return row

    @contextmanager
    def _span(self, op, name, attrs):
        attrs = {**attrs, "sentry.op": op}
        if self.mode == "off":
            yield _Span(None, attrs)
            return
        raw = self._sdk.start_span(name=name, attributes=attrs.copy())
        self._active[raw.span_id] = (name, attrs)
        try:
            with raw:
                yield _Span(raw, attrs)
        finally:
            del self._active[raw.span_id]

    @contextmanager
    def _scope(self):
        sdk = self._sdk
        # new_trace updates BOTH scopes. Keep the host application's client intact.
        with self._use_isolation(sdk.Scope()), self._use_scope(sdk.Scope(client=self._client)):
            sdk.new_trace()
            yield

    @contextmanager
    def run(self, case_id, policy, domain, *, source="replay"):
        if self._receipt or self._running:
            raise RuntimeError("Start a new batch or finish the current run")
        if (not _ID.fullmatch(case_id) or policy != "adaptive"
                or domain not in {"warehouse", "booking"} or source not in {"replay", "live"}):
            raise ValueError("Unsupported Sentinel run")
        base = {_F + "case_id": case_id, _F + "policy": policy,
                _F + "domain": domain, _F + "source": source}
        op, name, extra = "frankenstate.run", "Sentinel replay", {}
        if source == "live":
            op, name = "gen_ai.invoke_agent", "invoke_agent Sentinel"
            extra = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "Sentinel"}
        self._running = True
        try:
            with self._scope() if self.mode != "off" else nullcontext():
                with self._span(op, name, {**base, **extra}) as root:
                    if self.mode != "off":
                        # Materialize the segment's sampling context on the active
                        # scoped client before the SDK's background timer can run.
                        # Discard the returned header. Nothing is propagated by us.
                        self._sdk.get_baggage()
                    run = _Run(self, root, base)
                    if run.trace_id:
                        self._ids.append(run.trace_id)
                    try:
                        yield run
                        if not run._finished:
                            raise RuntimeError("Incomplete Sentinel run")
                    except Exception:
                        if run.trace_id:
                            self._logger.error(_FAILURE)
                        raise
                    else:
                        if run.trace_id:
                            attrs = root._attributes
                            warn = attrs.get(_F + "receipt_ok") is False or attrs.get(_F + "changed")
                            (self._logger.warning if warn else self._logger.info)(_SUMMARY)
                    finally:
                        run._finished = True
        finally:
            self._running = False

    def close(self):
        """Flush once per batch. A client-side flush is never a server receipt."""
        if self._running:
            raise RuntimeError("Finish the active run before closing telemetry")
        if self._receipt:
            return self._receipt
        status = "disabled"
        if self.mode != "off":
            try:
                self._client.close(timeout=5)
            except Exception:
                status = "sdk_flush_failed"
            else:
                status = "sdk_flush_unconfirmed"
                if self.mode == "memory":
                    actual = {"spans": len(self.spans), "logs": len(self.logs)}
                    roots = {s["trace_id"]: s["span_id"] for s in self.spans if s["is_segment"]}
                    logged = {log["trace_id"]: log["span_id"] for log in self.logs}
                    complete = (actual == self._counts and roots == logged
                                and len(roots) == len(self._ids) == len(self.logs)
                                and roots.keys() == set(self._ids))
                    status = "memory_serialized" if complete else "memory_incomplete"
        self._receipt = {"mode": self.mode, "status": status, "traces": len(self._ids),
                         **self._counts, "trace_ids": list(self._ids)}
        return self._receipt
