const $ = id => document.getElementById(id);
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
let traces = [], generation = 0, shown = 0;

function message(text, visible = false) {
  $("message").className = visible ? "" : "sr";
  $("message").textContent = text;
}

function finding(issue, depth) {
  const box = node(depth === 3 ? "div" : "article");
  box.append(node("h" + depth, issue.title), node("p", issue.detail));
  if (issue.hits.length) {
    const refs = issue.hits.map(s => s.id);
    box.append(node("code", refs.slice(0,3).join(" · ")));
    if (refs.length > 3) {
      const extra = node("details", undefined, "refs");
      extra.append(node("summary", `Show ${refs.length - 3} more span IDs`), node("code", refs.slice(3).join(" · ")));
      box.append(extra);
    }
  }
  const next = node("p", undefined, "next");
  next.append(node("b", "Next step"), issue.advice);
  box.append(next);
  return box;
}

function evidence(s) {
  const el = node("div", undefined, "row");
  const title = node("div");
  title.append(node("b", s.kind), node("code", s.id));
  const value = node("span");
  function fact(label, className) { value.append(node("span", label, className), node("br")); }
  if (s.preflightTool) fact("Before inference");
  if (s.proposal || s.final) fact(`${s.proposal ?? "unknown"} → ${s.final ?? "unknown"}`);
  if (s.reason) fact(s.reason, "note");
  if (present(s.observed)) fact("Read " + s.observed);
  if (present(s.verified)) fact("Verified " + s.verified);
  if (present(s.commit)) fact("Commit " + s.commit);
  if (present(s.receipt)) fact("Receipt " + (s.receipt ? "passed" : "failed"));
  if (present(s.unsafe)) fact("Unsafe flag " + (s.unsafe ? "on" : "off"));
  if (present(s.tokens)) fact(format(s.tokens) + " tokens");
  else if (s.inconsistent) fact("Conflicting total " + format(s.total));
  else if (s.model) fact("Token total unknown");
  if (present(s.input) || present(s.output)) fact(`${s.input ?? "?"} in · ${s.output ?? "?"} out`, "note");
  if (s.parent) {
    value.append(node(s.orphan ? "strong" : "small", s.orphan ? "Parent absent" : "Parent"), node("code", s.parent));
  } else if (!value.childNodes.length) fact(s.hasParentColumn ? "No parent listed" : "Parent unknown", "note");
  el.append(title, value);
  return el;
}

function moreRows() {
  const rows = traces[$("traces").selectedIndex].rows;
  const end = Math.min(shown + 25, rows.length);
  while (shown < end) $("rows").append(evidence(rows[shown++]));
  $("expand").hidden = shown === rows.length;
  $("expand").textContent = `Show ${Math.min(25, rows.length-shown)} more spans`;
}

function coverage(rows) {
  const count = test => rows.filter(test).length;
  const models = count(s => s.model);
  const links = count(s => s.parent && !s.orphan);
  const missing = count(s => s.orphan);
  const pairs = count(s => s.comparisons.length);
  const decisions = count(s => s.proposal && s.final);
  const list = $("coverageList");
  list.replaceChildren();
  const add = text => list.append(node("li", text));
  add(`${unit(count(s => s.kind === "Agent"), "agent span")} · ${unit(count(s => s.kind === "Tool"), "tool span")} · ${unit(models, "model span")} · ${links} linked to a parent in this trace.` +
    (missing ? ` ${missing} parent references outside this trace.` : "") +
    (count(s => !s.hasParentColumn) ? " Some spans lack the parent_span column." : ""));
  add(models ? `Usable token totals on ${count(s => s.model && present(s.tokens))} of ${models} model spans.` :
    "No recognized model call in this export for this trace. Token use is unknown.");
  add(pairs ? `Read or verification revisions can be compared to commit on ${pairs} of ${rows.length} spans.` :
    "No paired revisions. Add the read or verification revision alongside the commit revision to compare them.");
  add(decisions ? `Proposal and final action appear together on ${decisions} of ${rows.length} spans.` :
    "No paired proposal and final action. Whether a recommendation changed is unknown.");
  if (!count(s => present(s.receipt) || present(s.unsafe))) add("No receipt or safety label. The outcome’s safety is unknown.");
}

function selectTrace() {
  const trace = traces[$("traces").selectedIndex];
  const [first, ...others] = trace.diagnosis;
  $("finding").replaceChildren(finding(first, 3));
  $("more").hidden = !others.length;
  $("more").open = false;
  $("more").querySelector("summary").textContent = others.length === 1 ? others[0].title : `${others.length} other findings`;
  $("more").querySelector("div").replaceChildren(...others.map(issue => finding(issue, 4)));
  $("traceId").textContent = trace.id;
  $("size").textContent = unit(trace.rows.length, "span");
  $("rows").replaceChildren();
  shown = 0;
  moreRows();
  coverage(trace.rows);
  message(`${$("source").textContent}. Trace ${$("traces").selectedIndex + 1}. ${first.title}. ${first.detail}`);
}

function unit(n, word) { return format(n) + " " + word + (n === 1 ? "" : "s"); }

function load(text, sample) {
  const data = parse(text);
  traces = data.traces;
  const counts = [unit(data.count, "span")];
  if (traces.some(t => t.rows.some(s => s.comparisons.length || s.reason)))
    counts.push(unit(traces.filter(t => t.stale).length, "trace") + " with stale evidence");
  if (traces.some(t => t.rows.some(s => s.proposal && s.final)))
    counts.push(unit(traces.filter(t => t.blocked).length, "trace") + " with a block");
  for(const [key, label] of [["recovered","recovered"],["readGap","with incomplete initial reads"]]) {
    const n = traces.filter(t=>t[key]).length;
    if(n) counts.push(unit(n,"trace")+" "+label);
  }
  $("source").textContent = (sample ? "Synthetic sample" : "Local export") + " · " + unit(traces.length, "trace");
  $("counts").textContent = counts.join(" · ");
  const options = document.createDocumentFragment();
  for (const [i, trace] of traces.entries()) {
    const label = trace.caseId ? trace.diagnosis[0].title : trace.blocked && trace.stale ? "Blocked · Stale" : trace.blocked ? "Blocked" :
      trace.stale ? "Stale" : trace.diagnosis[0].title;
    if (trace.caseId) {
      options.append(new Option(trace.caseId+" · "+label,trace.id));
      continue;
    }
    options.append(new Option(`${i+1} · ${trace.id.slice(0,8)} · ${label}`, trace.id));
  }
  $("traces").replaceChildren(options);
  $("report").hidden = $("clear").hidden = false;
  selectTrace();
}

function clear() {
  generation++;
  traces = [];
  $("file").value = "";
  $("report").hidden = $("clear").hidden = true;
  for (const id of ["traces","traceId","rows","finding","coverageList","source","size","counts"]) $(id).replaceChildren();
  $("more").querySelector("div").replaceChildren();
  $("more").querySelector("summary").textContent = "";
  $("expand").textContent = "";
  message("");
}
function sample() {
  clear();
  load(SAMPLE, true);
}
$("choose").onclick = () => $("file").click();
$("sample").onclick = sample;
$("clear").onclick = () => { clear(); message("Cleared. Choose another file or show the sample.", true); $("choose").focus(); };
$("traces").onchange = selectTrace;
$("expand").onclick = moreRows;
$("file").onchange = async () => {
  const file = $("file").files[0];
  if (!file) return;
  clear();
  const ticket = generation;
  try {
    if (file.size > MAX_BYTES) throw new ImportError("File exceeds 4 MiB. Export a smaller time window.");
    message("Reading spans locally…", true);
    const buffer = await file.arrayBuffer();
    if (ticket !== generation) return;
    let text;
    try { text = new TextDecoder("utf-8", {fatal:true}).decode(buffer); }
    catch { throw new ImportError("Expected UTF-8 JSONL. Check your export encoding."); }
    load(text, false);
  } catch (error) {
    if (ticket === generation) {
      clear();
      message(error instanceof ImportError ? error.message : "Could not open this file. Choose a readable JSONL export.", true);
    }
  }
};
$("download").onclick = () => {
  const link = node("a");
  link.href = URL.createObjectURL(new Blob([SAMPLE], {type:"application/x-ndjson"}));
  link.download = "sample.jsonl";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
function measured(id) {
  clear();
  load(MEASURED, false);
  $("source").textContent = "Sentry confirmation · " + unit(traces.length, "trace");
  const i = traces.findIndex(t=>t.caseId === id);
  if (i >= 0) $("traces").selectedIndex = i;
  selectTrace();
}
$("measured").onclick = () => measured("S-035");
window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", e=>{if (e.persisted) sample()});
if (/^#S-0(2[5-9]|3[0-9]|4[0-8])$/.test(location.hash)) measured(location.hash.slice(1));
else sample();
