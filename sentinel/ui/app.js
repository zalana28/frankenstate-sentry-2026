'use strict';
const $ = id => document.getElementById(id);
const {orders, metrics, hashes} = JSON.parse($('data').textContent);
const fields = ['stock', 'approved'];
const names = {stock: 'Stock', approved: 'Approval'};
const show = (field, value) => field === 'stock' ? value + (value === 1 ? ' unit' : ' units') : value ? 'Granted' : 'Denied';
const revision = number => 'r' + number;
const resultName = {recommend: 'Recommend', defer: 'Defer', unknown: 'Unresolved'};

function current(order) {
  return Object.fromEntries(fields.filter(f => order[f].revision === order.commit).map(f => [f, order[f].value]));
}
function decide(values) {
  if (values.stock === 0 || values.approved === false) return 'defer';
  if (values.stock > 0 && values.approved === true) return 'recommend';
  return 'unknown';
}
function describe(values) {
  if (values.stock === 0) return 'No stock remains at commit. Approval cannot change the outcome.';
  if (values.approved === false) return 'Approval was denied at commit. Stock cannot change the outcome.';
  if (decide(values) === 'recommend') return 'Stock is positive and approval is granted at the same revision.';
  if (!Object.keys(values).length) return 'Both results are old. Neither can settle this order.';
  return (values.stock === undefined ? 'Stock is' : 'Approval is') + ' still unknown at commit.';
}

let order;
let reads;
let values;
function loadCase(id) {
  order = orders.find(row => row.case_id === id);
  $('cases').value = id;
  reads = [];
  values = current(order);
  $('proposal').textContent = order.actual === 'recommend' ? 'Qwen recommended shipping.' : 'Qwen chose to defer.';
  $('asof').textContent = 'At ' + revision(order.commit);
  $('facts').innerHTML = fields.map(f => {
    const read = order[f];
    const label = read.current ? 'Current' : 'Old';
    return '<tr><th scope="row">' + names[f] + '</th><td>' + show(f,read.value) +
      '</td><td><span class="' + (read.current ? 'fresh' : 'old') + '">' + label + ' · ' + revision(read.revision) + '</span></td></tr>';
  }).join('');
  $('evidence').open = false;
  paint();
}

function check(field) {
  if (decide(values) !== 'unknown' || reads.includes(field)) return;
  values[field] = order.v2[field].value;
  reads.push(field);
  paint();
  $('result').focus({preventScroll:true});
  const rect = $('result').getBoundingClientRect();
  if (rect.bottom > innerHeight - 32 || rect.top < 0) $('result').scrollIntoView({block:'nearest'});
}
function paint() {
  const state = decide(values);
  const last = reads.at(-1);
  const checked = !!last;
  const settled = state !== 'unknown';
  $('prompt').textContent = !checked ? (settled ? 'The original reads already give an answer.' : 'You have one more read.')
    : !settled ? 'One read was not enough.'
    : state === order.actual ? 'The evidence supports that decision.' : 'The evidence rules out that decision.';
  $('count').textContent = reads.length + (reads.length === 1 ? ' extra read' : ' extra reads');
  $('rule').textContent = 'Ship only with positive stock and approval at the same commit revision.';
  fields.forEach(f => {
    $(f).disabled = settled || reads.includes(f);
    $(f).textContent = reads.includes(f) ? names[f] + ' checked' : 'Check ' + names[f].toLowerCase();
    $(f).classList.toggle('checked', reads.includes(f));
  });
  if (checked && !settled) $('rule').textContent = 'Try a second read to finish this order, or replay to choose differently.';
  if (settled && !checked) $('rule').textContent = 'The original evidence already settles this case. No extra reads needed.';
  const after = checked ? reads.map(f =>
    names[f] + ' · ' + show(f,order[f].value) + ' → ' + show(f,values[f]) + ' (v2)'
  ).join('<br>') : 'Commit · ' + revision(order.commit);
  const title = !checked && !settled ? 'Can this ship?' : resultName[state];
  let detail = describe(values);
  if (checked && order[last].current) detail = names[last] + ' was already current. ' + detail;
  if (!checked && !settled) detail = Object.keys(values).length ? 'One result is old. Pick a field to see its value at the moment of the decision.' : 'Both tools read older revisions. A single veto would be enough to defer.';
  $('result').tabIndex = -1;
  $('result').innerHTML = '<div class="change">' + after + '</div><h2>' + title + '</h2><p>' + detail + '</p>';
  timeline();
  evidence();
}
function timeline() {
  const start = order.commit - 3;
  const labels = Array.from({length:4}, (_,i) => '<span style="left:' + (i*100/3) + '%">' + revision(start+i) + '</span>').join('');
  $('timeline').innerHTML = '<div class="ticks">' + labels + '</div>' + fields.map(f => {
    const pos = (order[f].revision - start)*100/3;
    const changed = reads.includes(f);
    return '<div class="lane"><span>' + names[f] + '</span><div class="line" style="--at:' + pos + '%">' +
      '<i class="dot ' + (order[f].current ? 'now' : '') + '"></i>' +
      (changed ? '<i class="bridge"></i><i class="dot arrival"></i>' : '') + '</div></div>';
  }).join('');
}
function evidence() {
  $('origin').textContent = order.case_id + ' · Commit ' + revision(order.commit) + ' · v0 action ' + order.actual;
  let text = '<div>v0 trace <code>' + order.trace + '</code><br>warehouse.record_recommendation · <code>' + order.record + '</code></div>';
  function span(f,item) {
    return '<div><code>warehouse.read_' + f + '</code> · ' + item.value + ' at ' + revision(item.revision) +
      '<br>Span <code>' + item.span + '</code></div>';
  }
  text += fields.map(f => span(f,order[f])).join('');
  if (reads.length) {
    text += '<div>v2 trace <code>' + order.v2[reads[0]].trace + '</code></div>';
    text += reads.map(f => span(f,order.v2[f])).join('');
  }
  $('records').innerHTML = text;
}

// Pass one gives each unresolved order one stale field in case ID order.
// A positive first answer may still need a second field in pass two.
function simulate(limit) {
  const batch = orders.map(current);
  let spent = 0;
  for (let pass = 0; pass < 2; pass++) {
    for (const [i, vals] of batch.entries()) {
      if (spent >= limit) break;
      if (decide(vals) !== 'unknown') continue;
      const field = fields.find(f => !(f in vals));
      vals[field] = orders[i].v2[field].value;
      spent++;
    }
  }
  return batch.map(decide);
}
function budget() {
  const limit = Number($('limit').value);
  const decisions = simulate(limit);
  const count = state => decisions.filter(d => d === state).length;
  $('spent').textContent = limit + (limit === 1 ? ' field' : ' fields');
  $('limit').setAttribute('aria-valuetext', $('spent').textContent);
  $('cells').innerHTML = decisions.map(d => '<i class="' + d + '"></i>').join('');
  const unsettled = decisions.indexOf('unknown');
  $('review').hidden = unsettled < 0;
  if (unsettled >= 0) {
    $('review').dataset.case = orders[unsettled].case_id;
    $('review').textContent = 'Replay unresolved order ' + orders[unsettled].case_id;
  }
  $('totals').innerHTML = '<b>' + (48-count('unknown')) + ' of 48 settled</b>' +
    '<span class="recommend">' + count('recommend') + ' recommend</span><span class="defer">' + count('defer') + ' defer</span><span class="unknown">' + count('unknown') + ' unresolved</span>';
}
function overview() {
  const r = metrics.reads;
  $('bars').innerHTML = [['Stop when decided',r.stock_first],['Refresh every old field',r.stale],['Refresh both every time',r.all]].map(([name,n]) =>
    '<div>' + name + '<b>' + n + '</b><div class="track"><div style="width:' + (n/r.all*100) + '%"></div></div></div>').join('');
  $('saving').textContent = 'Stopping early saves ' + (r.stale-r.stock_first) + ' reads over checking every old field and ' + (r.all-r.stock_first) + ' over checking both. Starting with approval also takes ' + r.approval_first + ' reads.';
  $('boundary').innerHTML = '<b>At 36 reads, the rule matches all ' + metrics.correct + ' eligibility labels with ' + metrics.unsafe + ' unsafe recommendations.</b> This is a rule reconstruction on fixed snapshots. Qwen made 20 unsafe recommendations in the original v0 run. No model was rerun here.';
  $('warnings').innerHTML = [['mixed','Revisions differ'],['uncertain','Eligibility is unresolved'],['unproven','Recommendation lacks proof']].map(([key,name]) =>
    '<tr><th scope="row">' + name + '</th><td>' + metrics.risk[key].tp + ' / 20</td><td>' + metrics.risk[key].fp + ' / 28</td></tr>').join('');
  $('hashes').innerHTML = Object.entries(hashes).map(([file,id]) => '<p>' + file + ' · SHA-256<br><code>' + id + '</code></p>').join('');
  budget();
}

orders.forEach(row => $('cases').add(new Option(row.case_id,row.case_id)));
$('cases').onchange = e => loadCase(e.target.value);
$('reset').onclick = () => loadCase(order.case_id);
fields.forEach(f => $(f).onclick = () => check(f));
$('limit').oninput = budget;
document.querySelectorAll('[data-case],#review').forEach(button => button.onclick = () => {
  loadCase(button.dataset.case);
  $('title').focus({preventScroll:true});
  $('replay').scrollIntoView();
});
loadCase('D-01-B');
overview();
