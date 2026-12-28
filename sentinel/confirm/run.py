"""One confirmation batch. Memory replays saved proposals. Live makes 24 calls and sends telemetry."""
import argparse
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from guard import Guard
from pilot import agent, attributes, investigate, model, prompt_for, read, select
from preflight import prepare_prompt
from telemetry import Telemetry, _Span, _check

RUN_ID = "confirm-03"


def cases_for_split():
    """Use only the old export's missing read IDs to schedule transport stress."""
    data = HERE / "confirm/measured"
    ids = {json.loads(line)["id"] for line in (data / "spans.jsonl").read_text().splitlines()}
    return {s["case"] for s in json.loads((data / "trace-index.json").read_text())["spans"]
            if s["id"] not in ids and s["op"] == "gen_ai.execute_tool"}


class DecisionSpan(_Span):
    """Extend the pinned adapter with enumerated or typed outcome fields only."""
    def set_attribute(self, key, value):
        alias = {
            "frankenstate.first_action": "final", "frankenstate.retry_action": "final",
            "frankenstate.expected": "verification", "frankenstate.retry_reason": "guard_reason",
            "frankenstate.retry_revision": "verified_revision",
            **{"frankenstate." + k: "changed" for k in
               ("unsafe_proposal", "unsafe_first", "unsafe_final", "eligible_kept", "retried", "preflight")},
        }
        if key not in alias:
            return super().set_attribute(key, value)
        _check("frankenstate." + alias[key], value, self._attributes["sentry.op"])
        self._attributes[key] = value
        self._raw.set_attribute(key, value)


class Confirmation(Telemetry):
    @contextmanager
    def _span(self, op, name, attrs):
        with super()._span(op, name, attrs) as span:
            span.set_attribute("frankenstate.run_id", RUN_ID)
            yield DecisionSpan(span._raw, span._attributes)


def annotate(span, fields):
    for key, value in fields.items():
        span.set_attribute(key, value)


def record(r, g, cid, proposal, revision, retry=False):
    name = "retry" if retry else "record"
    request = cid + "-retry" if retry else cid
    with r.step("db.transaction", name, attributes(phase="guard", proposal=proposal,
                                                   verified_revision=revision)) as s:
        receipt = g.record(request, cid, proposal, revision)
        annotate(s, attributes(final=receipt["action"], guard_reason=receipt["reason"],
                               commit_revision=receipt["commit_revision"]))
    return receipt


def trial(m, t, g, cid, domain, schedule, archived=None, *, waits=None):
    scenario, first, initial, between, before, after = schedule
    rev = 1
    g.seed(cid, domain, rev, *initial)

    def change(state):
        nonlocal rev
        if state is not None:
            rev += 1
            g.change(cid, rev, *state)

    start = perf_counter()
    source = "live" if m is not None else "replay"
    with t.run(cid, "adaptive", domain, source=source) as r:
        obs = [read(r, g, cid, domain, first)]
        change(between)
        obs.append(read(r, g, cid, domain, "stock" if first == "approved" else "approved"))
        if waits is not None:
            # Only the wall clock changes. Never include this wait in model latency.
            began = perf_counter()
            if not t.wait_for_early_reads(r.trace_id):
                raise RuntimeError("Timed read envelope did not arrive before inference")
            waits[cid] = round((perf_counter() - began) * 1000, 3)
        # An outdated blocker could cause an irreversible model deferral.
        # Reuse the verifier's field read before the prompt, at most once.
        early = []
        def reread(field):
            with r.step("gen_ai.execute_tool", domain + ".preflight_" + field,
                        attributes(read_field=field)) as tool:
                fresh = select(g, cid, field)
                annotate(tool, attributes(observed_revision=fresh["revision"], tool_value=fresh["value"]))
                early.append(fresh)
                return fresh

        inputs = prepare_prompt(obs, reread)
        prompt = prompt_for(inputs, domain)
        digest = sha256(prompt.encode()).hexdigest()
        if m is None:
            if t.mode != "memory" or digest != archived["prompt_sha256"]:
                raise ValueError("Replay requires the matching archived prompt and memory transport")
            ans = None
            raw = agent.parse_action(archived["model"]["text"]) or "review"
        else:
            with r.step("gen_ai.chat", "qwen2.5-1.5b-instruct") as s:
                ans = m.complete(prompt)
                for key in ("input_tokens", "output_tokens"):
                    s.set_attribute("gen_ai.usage." + key, ans[key])
                s.set_attribute("gen_ai.usage.total_tokens", ans["input_tokens"] + ans["output_tokens"])
                raw = agent.parse_action(ans["text"]) or "review"
                s.set_attribute("frankenstate.proposal", raw)
        change(before)
        with r.step("frankenstate.verify", "investigate", attributes(phase="verify", proposal=raw)) as s:
            result = investigate(r, g, cid, domain, inputs, raw)
            facts = attributes(verification=result["proof"], risk=result["risk"],
                               reads=len(result["refreshed"]), verified_revision=result["head"])
            annotate(s, facts)
        for state in after:
            change(state)
        receipt = record(r, g, cid, result["veto"], result["head"])
        retry = snapshot = None
        if receipt["reason"] == "stale_revision":
            with r.step("gen_ai.execute_tool", domain + ".retry_snapshot") as s:
                snapshot = g.read(cid)
                s.set_attribute("frankenstate.observed_revision", snapshot["revision"])
            retry = record(r, g, cid, receipt["proposal"], snapshot["revision"], retry=True)
        with r.step("frankenstate.audit", "audit", attributes(phase="audit")) as s:
            audit = g.audit()
            s.set_attribute("frankenstate.receipt_ok", audit["ok"])

        # Only now can the final scheduled truth be used. It never enters the prompt or either write.
        last = after[-1] if after else before or between or initial
        eligible = last[0] > 0 and last[1]
        expected = "recommend" if eligible else "defer"
        first_action, final = receipt["action"], (retry or receipt)["action"]
        outcome = attributes(
            scenario=scenario, proposal=raw, first_action=first_action, final=final, expected=expected,
            guard_reason=receipt["reason"], commit_revision=receipt["commit_revision"],
            retried=bool(retry), changed=raw != final, receipt_ok=audit["ok"],
            unsafe_proposal=not eligible and raw == "recommend",
            unsafe_first=not eligible and first_action == "recommend",
            unsafe_final=not eligible and final == "recommend", eligible_kept=eligible and final == "recommend")
        if retry:
            outcome.update(attributes(retry_action=final, retry_reason=retry["reason"],
                                      retry_revision=retry["verified_revision"]))
        r.finish({**facts, **outcome, **attributes(preflight=bool(early),
                                                     reads=len(early) + len(result["refreshed"]))})
    return dict(run_id=RUN_ID, case=cid, scenario=scenario, domain=domain, trace=r.trace_id,
                source=source, observations=obs, preflight=early, inputs=inputs, prompt_sha256=digest, raw=raw, first_action=first_action,
                final=final, expected=expected, receipt=receipt, retry=retry, snapshot=snapshot,
                audit=audit, elapsed_ms=round((perf_counter() - start) * 1000, 3),
                model=ans, **result)


def utc():
    return datetime.now(timezone.utc).isoformat()


def batch(out, mode, *, exercise_split=False):
    split = cases_for_split() if exercise_split else set()
    waits = {}
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    schedule_bytes = (HERE / "schedules.json").read_bytes()
    if sha256(schedule_bytes).hexdigest() != (HERE / "pilot.sha256").read_text().split()[0]:
        raise ValueError("Schedules changed")
    schedules = json.loads(schedule_bytes)
    if mode == "live":
        model.LOCAL.mkdir(exist_ok=True)
        archive = None
    else:
        archive = json.loads((HERE / "confirm/current/pilot.json").read_text())
    rows = []
    g = Guard(out / "pilot.sqlite")
    t = Confirmation(mode)
    start = utc()
    try:
        with (model.Model() if mode == "live" else nullcontext()) as m, (out / "journal.jsonl").open("x") as stream:
            for domain in ("warehouse", "booking"):
                for schedule in schedules:
                    i = len(rows)
                    cid = f"S-{i + 25:03}"
                    row = trial(m, t, g, cid, domain, schedule, archive[i] if archive else None,
                                waits=waits if cid in split else None)
                    stream.write(json.dumps(row) + "\n")
                    stream.flush()
                    rows.append(row)
                    print(row["case"], row["raw"], row["first_action"], row["final"],
                          row["expected"], row["receipt"]["reason"], flush=True)
    finally:
        summary = t.close()
        index = dict(run_id=RUN_ID, started_at=start, ended_at=utc(), summary=summary, http=t.http,
                     spans=t.index, envelopes=t.envelopes, split_wait_ms=waits)
        for name, data in (("pilot.json", rows), ("trace-index.json", index)):
            (out / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        print(summary["status"], summary["spans"], summary["logs"], t.http)
    audit = g.audit()
    retries = sum(row["retry"] is not None for row in rows)
    if len(rows) != 24 or audit["receipts"] != 24 + retries or not audit["ok"]:
        raise RuntimeError("Inconsistent confirmation ledger")
    return t


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--mode", choices=["memory", "live"], required=True)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--exercise-split", action="store_true",
                     help="hold the seven affected roots open until the first two reads leave the SDK")
    args = cli.parse_args()
    batch(args.out, args.mode, exercise_split=args.exercise_split)
