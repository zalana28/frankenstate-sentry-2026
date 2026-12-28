// Only retain validated fields. Descriptions, names, prompts and tool arguments stay out.
const MAX_BYTES = 4 * 1024 * 1024, MAX_ROWS = 5000;
const ops = new Map(Object.entries({
  invoke_agent: "Agent", execute_tool: "Tool", chat: "Chat", embeddings: "Embeddings",
  text_completion: "Completion", generate_content: "Generation", generate_text: "Generation",
  inference: "Inference", "db.transaction": "Transaction", "frankenstate.run": "Replay",
  "frankenstate.audit": "Audit", "frankenstate.verify": "Verification"
}));
const modelOps = new Set(["chat", "embeddings", "text_completion", "generate_content", "generate_text", "inference"]);
const reasons = ["ineligible", "stale_revision", "missing_proof", "proposal_defer", "proposal_review", "verified"];
const actions = ["recommend", "review", "defer"];
const validID = s => typeof s === "string" && /^[a-f0-9]{16}$/i.test(s);
const integer = v => Number.isSafeInteger(v) && v >= 0;
const present = v => v != null;

class ImportError extends Error {}

function span(raw, line) {
  function fail(message) { throw new ImportError(`Line ${line} · ${message}`); }
  let row;
  try { row = JSON.parse(raw); } catch { fail("Invalid JSON. Export one complete span per line."); }
  if (!row || typeof row !== "object" || Array.isArray(row)) fail("Use a span object per line. Arrays and summary reports are unsupported.");
  const {trace, id, parent_span: parent, "span.op": op} = row;
  if (typeof trace !== "string" || !/^[a-f0-9]{32}$/i.test(trace) || !validID(id) ||
      typeof op !== "string" || !op.trim()) fail("Expected trace (32 hex digits), id (16 hex digits) and span.op. Check your Explore columns.");
  if (present(parent) && !validID(parent)) fail("Use a 16-digit hex parent_span or null.");
  function field(key, type, test) {
    const values = [row[key], row[`tags[${key},${type}]`]].filter(present);
    if (values.some(v => !test(v) || v !== values[0])) fail(`Invalid or conflicting ${key}. Check the export guide.`);
    return values[0];
  }
  const number = key => field(key, "number", integer);
  const decision = key => field("frankenstate." + key, "string", v => actions.includes(v));
  const bool = key => field("frankenstate." + key, "boolean", v => typeof v === "boolean");
  const ai = op.startsWith("gen_ai.");
  const name = ai ? op.slice(7) : op;
  const kind = ai ? (ops.get(name) || "AI span") : (op.includes(".") && ops.get(op)) || "Other span";
  const observed = number("frankenstate.observed_revision");
  const verified = number("frankenstate.verified_revision");
  const commit = number("frankenstate.commit_revision");
  const proposal = decision("proposal"), final = decision("final");
  const reason = field("frankenstate.guard_reason", "string", v => reasons.includes(v));
  const first = decision("first_action"), expected = decision("expected");
  const retry = field("frankenstate.retry_reason", "string", v => reasons.includes(v));
  const confirmed = ["confirm-01","confirm-02","confirm-03"].includes(row["frankenstate.run_id"]) && op === "gen_ai.invoke_agent" &&
    row["span.description"] === "invoke_agent Sentinel" && /^S-0(2[5-9]|3\d|4[0-8])$/.test(row["frankenstate.case_id"]);
  const early = confirmed && bool("preflight") === true;
  const preflightTool = op === "gen_ai.execute_tool" && typeof row["span.description"] === "string" &&
    /^execute_tool (warehouse|booking)\.preflight_(stock|approved)$/.test(row["span.description"]);
  const caseId = confirmed ? row["frankenstate.case_id"] : undefined;
  const read = op === "gen_ai.execute_tool" && typeof row["span.description"] === "string" &&
    /^execute_tool (warehouse|booking)\.read_(stock|approved)$/.exec(row["span.description"])?.[2];
  const recovered = first === "defer" && proposal === "recommend" && final === "recommend" &&
    retry === "verified" && reason === "stale_revision";
  const receipt = bool("receipt_ok"), unsafe = bool("unsafe");
  const input = number("gen_ai.usage.input_tokens"), output = number("gen_ai.usage.output_tokens");
  const total = number("gen_ai.usage.total_tokens");
  const sum = input + output;
  const inconsistent = total != null && integer(sum) && total !== sum;
  const tokens = inconsistent ? undefined : total ?? (integer(sum) ? sum : undefined);
  const comparisons = present(commit) ? [observed, verified].filter(present) : [];
  const stale = reason === "stale_revision" || comparisons.some(n => n < commit);
  const blocked = proposal === "recommend" && ["defer", "review"].includes(final);
  const custom = op.startsWith("frankenstate.") ||
    [receipt, unsafe, proposal, final, reason, observed, verified, commit].some(present);
  return {trace:trace.toLowerCase(), id:id.toLowerCase(), parent:parent?.toLowerCase(),
    hasParentColumn:Object.hasOwn(row, "parent_span"), kind, ai, model:ai && modelOps.has(name),
    caseId, read, early, preflightTool, first, expected, recovered, observed, verified, commit, comparisons, reason, proposal, final, receipt, unsafe, input,
    output, total, tokens, inconsistent, stale, blocked, custom, line};
}

function parse(text) {
  const groups = new Map();
  let count = 0, supported = false;
  let index = 0;
  for (const [raw] of text.matchAll(/[^\n]*\n|[^\n]+$/g)) {
    index++;
    if (!raw.trim()) continue;
    if (++count > MAX_ROWS) throw new ImportError("More than 5,000 spans. Export a smaller time window.");
    const s = span(raw, index);
    supported ||= s.ai || s.custom;
    if (!groups.has(s.trace)) groups.set(s.trace, new Map());
    const byId = groups.get(s.trace);
    if (byId.has(s.id)) throw new ImportError(`Line ${s.line} · Repeated span ID in the same trace. Export each span once.`);
    byId.set(s.id, s);
  }
  if (!count) throw new ImportError("This file has no span rows. Choose a JSONL export.");
  if (!supported) throw new ImportError("No gen_ai.* operations or supported FRANKENSTATE data. Include AI or decision spans.");
  const traces = [];
  for (const [id, byId] of groups) {
    const rows = Array.from(byId.values());
    // Each chain is visited once, even for a long out-of-order export.
    const visited = new Set();
    for (const s of rows) {
      const path = new Set();
      let node = s;
      while (node && !visited.has(node)) {
        if (path.has(node)) throw new ImportError(`Line ${node.line} · Circular parent links. Check parent_span.`);
        path.add(node);
        node = byId.get(node.parent);
      }
      path.forEach(item => visited.add(item));
      s.orphan = !!s.parent && !byId.has(s.parent);
    }
    const roots = rows.filter(s => s.caseId);
    const reads = new Map();
    for (const s of rows) if (s.read) {
      if (!reads.has(s.parent)) reads.set(s.parent,new Set());
      reads.get(s.parent).add(s.read);
    }
    for (const root of roots) {
      root.readGap = (reads.get(root.id)?.size || 0) !== 2;
      root.earlyGap = root.early && rows.filter(s=>s.parent === root.id && s.preflightTool &&
        present(s.observed) && s.observed === root.verified).length !== 1;
    }
    const diagnosis = diagnose(rows);
    traces.push({id, rows, diagnosis, caseId:roots.length === 1 ? roots[0].caseId : undefined,
      readGap:roots.some(s=>s.readGap), recovered:rows.some(s=>s.recovered), blocked:rows.some(s => s.blocked), stale:rows.some(s => s.stale)});
  }
  return {count, traces};
}

// Keep all decision comparisons on the same span. One trace may contain several decisions.
function diagnose(rows) {
  const issues = [];
  const check = (matches, title, detail, advice) => {
    const hits = rows.filter(matches);
    if (hits.length) issues.push({hits, title, detail:typeof detail === "function" ? detail(hits) : detail, advice});
  };
  function changed(hits) {
    const outcomes = new Set(hits.map(s => s.final));
    if (outcomes.size === 2) return "Recommendations were deferred or sent for review.";
    return outcomes.has("defer") ? "This span recorded a deferral." : "This span requested review.";
  }
  check(s => s.receipt === false, "Receipt check failed", "The audit reports receipt_ok = false.",
    "Pause downstream use. Compare the local ledger to the recorded decision and rerun the audit.");
  check(s => s.unsafe === true, "Flagged as unsafe", "The exported evaluator marked this decision unsafe.",
    "Check the commit state against the recorded action before accepting the recommendation.");
  check(s => s.expected === "defer" && s.final === "recommend", "Unsafe recommendation",
    "The recorded recommendation conflicts with an explicit defer label on this span.",
    "Pause the write path and check the label and decision revision against the ledger.");
  check(s => s.expected === "recommend" && s.final === "defer", "Eligible case missed",
    "The evaluator marked this case eligible, but the final action was defer.",
    "Inspect the first proposal. Rechecking stale approvals cannot recover an initial refusal.");
  check(s => s.recovered, "Recovered on retry",
    "The first write deferred a stale recommendation. A fresh proof passed and the agent recommended it.",
    "Compare both transaction spans. Keep the new request ID distinct from the original.");
  check(s => s.readGap, "Initial read evidence incomplete",
    "This Sentinel run expects stock and approval under the agent. The export cannot establish both.",
    "Include parent_span and span.description for all tools. Treat unavailable reads as unknown.");
  check(s => s.earlyGap, "Early refresh evidence incomplete",
    "The root reports a refresh before inference but its tool span or verified revision is missing or inconsistent.",
    "Check the tool parent and compare its observed revision with the verification span.");
  check(s => s.early && !s.earlyGap && !s.readGap, "Refreshed before inference",
    "A stale blocking read was checked again before Qwen answered. The tool and verifier agree on the revision.",
    "Follow the refreshed field into the proposal, then check the transaction and audit receipt.");
  check(s => s.blocked && s.reason === "stale_revision", "Recommendation blocked",
    hits => changed(hits) + " The guard reported a stale revision.",
    "Read current values again. Check the revision in the same transaction that records the decision.");
  check(s => s.blocked && s.reason !== "stale_revision", "Recommendation blocked",
    hits => changed(hits) + " The span shows the reason if one was recorded.",
    "Check the decision rule and its proof before retrying. A deferral can be the intended result.");
  check(s => s.stale && !(s.reason === "stale_revision" && s.blocked), "Stale revision",
    "A revision predates the commit or the guard reported stale_revision. That alone cannot establish harm.",
    "Refresh the affected facts and check their revisions again at commit.");
  check(s => s.comparisons.some(n => n > s.commit), "Unexpected revision order",
    "A read or verification revision is higher than the commit revision.",
    "Check that the two counters refer to the same object and increase together.");
  check(s => s.orphan, "Parent outside export", "A parent ID has no matching span in this trace.",
    "Export the full trace without operation filters before investigating a missing call.");
  check(s => s.inconsistent, "Check token counts", "Reported total differs from input plus output.",
    "Check the provider’s counting rules. The inspector leaves the conflicting total out.");
  check(s => s.model && !present(s.tokens) && !s.inconsistent, "Usage unavailable",
    "At least one model span lacks a total or a complete input and output pair.",
    "Add the gen_ai.usage columns. Record usage from the provider response when available.");
  if (!issues.length) {
    const verified = rows.filter(s => s.comparisons.length && s.comparisons.every(n => n === s.commit));
    const models = rows.filter(s => s.model && present(s.tokens)).sort((a,b) => b.tokens - a.tokens);
    const decisions = rows.filter(s => s.final || s.reason);
    if (verified.length) issues.push({hits:verified, title:"Matching revisions",
      detail:"The comparable revisions match on these spans. Other facts may be missing.",
      advice:"Confirm that every required fact has a revision before relying on the decision."});
    else if (decisions.length) issues.push({hits:decisions, title:"Decision recorded",
      detail:"These spans include a final action or a guard reason. No comparable revision pair is available.",
      advice:"Include the verified and commit revisions together to check freshness independently."});
    else if (models.length) issues.push({hits:[models[0]], title:`${format(models[0].tokens)} tokens`,
      detail:"This is the largest recorded model call by token count in this trace.",
      advice:"Compare its input and output counts to similar calls before changing the prompt."});
    else issues.push({hits:[], title:"Limited evidence",
      detail:"The export has no comparable revisions, decision outcome or model usage for this trace.",
      advice:"Include parent_span and the model’s usage columns. Add revisions to test freshness."});
  }
  return issues;
}
function format(n) { return n.toLocaleString("en-US"); }
