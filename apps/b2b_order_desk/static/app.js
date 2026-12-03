let sessionId = null; // in-memory only; never persisted
const $ = (id) => document.getElementById(id);
async function api(path, options = {}) {
  const headers = options.headers || {};
  if (sessionId) headers['Authorization'] = 'Bearer ' + sessionId;
  const r = await fetch(path, {...options, headers});
  return {status: r.status, body: await r.json()};
}
function cell(row, value) {
  const td = document.createElement('td'); td.textContent = String(value); row.appendChild(td);
}
async function refreshDashboard() {
  const r = await api('/api/v1/dashboard');
  if (r.status !== 200) return;
  const c = r.body.counters;
  const labels = [['Total orders', c.total], ['Awaiting clarification', c.awaiting_clarification],
    ['Awaiting approval', c.awaiting_approval], ['Held', c.held],
    ['Completed mock orders', c.completed_mock], ['Failed', c.failed]];
  const box = $('counters'); box.replaceChildren();
  labels.forEach(([label, value]) => {
    const card = document.createElement('div'); card.className = 'counter';
    const strong = document.createElement('strong'); strong.textContent = String(value);
    const span = document.createElement('span'); span.textContent = label;
    card.append(strong, span); box.appendChild(card);
  });
}
async function loadScenarios() {
  const r = await api('/api/v1/demo/scenarios');
  if (r.status !== 200) return;
  const box = $('scenarios'); box.replaceChildren();
  r.body.scenarios.forEach(s => {
    const btn = document.createElement('button'); btn.className = 'scenario';
    btn.textContent = s.title;
    btn.title = s.expectation;
    btn.onclick = () => {
      $('text').value = s.text; $('language').value = s.language;
      $('channel').value = s.channel;
      $('result').textContent = 'Expected: ' + s.expectation;
    };
    box.appendChild(btn);
  });
}
async function refresh() {
  const r = await api('/api/v1/orders');
  if (r.status !== 200) return;
  const table = $('orders'); table.replaceChildren();
  const head = document.createElement('tr');
  ['Order', 'Customer', 'Decision', 'Extraction', 'Status'].forEach(h => {
    const th = document.createElement('th'); th.textContent = h; head.appendChild(th);
  });
  table.appendChild(head);
  r.body.orders.forEach(o => {
    const tr = document.createElement('tr');
    [o.order_id, o.customer_id || '-', o.decision, o.processing_status || '-', o.transaction_status]
      .forEach(v => cell(tr, v));
    table.appendChild(tr);
  });
}
function renderStages(order) {
  const box = $('stages'); box.replaceChildren();
  (order.processing_stages || []).forEach(s => {
    const row = document.createElement('div'); row.className = 'stage ' + String(s.status);
    const label = document.createElement('strong'); label.textContent = s.label || s.stage;
    const detail = document.createElement('span'); detail.textContent = ' — ' + (s.detail || '');
    row.append(label, detail); box.appendChild(row);
  });
}
async function load(id) {
  const txn = await api(`/api/v1/orders/${id}/transaction`);
  $('transaction').textContent = JSON.stringify(txn.body, null, 2);
  renderStages(txn.body);
  const trace = await api(`/api/v1/orders/${id}/trace`);
  $('trace').textContent = JSON.stringify(trace.body.trace, null, 2);
  window.currentOrder = txn.body;
  const state = txn.body.lifecycle ? txn.body.lifecycle.state : '';
  const executed = txn.body.transaction_status === 'EXECUTED_MOCK' || state === 'COMPLETED';
  $('approve').disabled = executed || state !== 'HUMAN_APPROVAL_REQUIRED';
  $('execute').disabled = executed || state !== 'APPROVED';
}
function busy(button, busyState) {
  button.disabled = busyState;
  button.dataset.original = button.dataset.original || button.textContent;
  button.textContent = busyState ? 'Working…' : button.dataset.original;
}
$('loginBtn').onclick = async () => {
  busy($('loginBtn'), true);
  const r = await api('/api/v1/auth/login', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({token: $('token').value})});
  $('token').value = '';
  $('loginResult').textContent = r.status === 200 ? 'Signed in: ' + r.body.role : 'Login failed: ' + r.body.error;
  if (r.status === 200) { sessionId = r.body.session_id; await Promise.all([refresh(), refreshDashboard(), loadScenarios()]); }
  busy($('loginBtn'), false);
};
$('logout').onclick = async () => {
  if (sessionId) await api('/api/v1/auth/logout', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  sessionId = null; window.currentOrder = null; $('transaction').textContent = '';
  $('orders').replaceChildren(); $('counters').replaceChildren(); $('stages').replaceChildren();
};
$('refresh').onclick = refresh;
$('refreshDashboard').onclick = refreshDashboard;
$('submit').onclick = async () => {
  if ($('submit').disabled) return;
  busy($('submit'), true);
  const ch = $('channel').value;
  const text = $('text').value;
  const fileEl = $('fileInput');
  const defaultNames = {text: 'order.txt', audio: 'order.wav', image: 'order.png', pdf: 'order.pdf'};
  let filename = defaultNames[ch] || 'order.txt';
  let contentB64 = btoa(unescape(encodeURIComponent(text)));
  if (fileEl && fileEl.files && fileEl.files.length > 0) {
    const f = fileEl.files[0];
    filename = f.name;
    const buf = await f.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let bin = '';
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    contentB64 = btoa(bin);
  }
  const body = {filename, content_b64: contentB64,
    channel: ch, language: $('language').value, sender_ref: $('sender').value,
    allow_partial: false};
  if (ch === 'text') body.text = text;
  const result = await api('/api/v1/orders', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  $('result').textContent = result.status === 201
    ? 'Order received: ' + result.body.order_id + ' — ' + result.body.decision
    : 'Could not process order: ' + (result.body.error || result.body.message || result.status);
  if (result.status === 201) { await refresh(); await refreshDashboard(); await load(result.body.order_id); }
  busy($('submit'), false);
};
$('approve').onclick = async () => {
  if (!window.currentOrder || $('approve').disabled) return;
  busy($('approve'), true);
  const r = await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`,
    {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'approve'})});
  if (r.status < 200 || r.status >= 300) {
    $('result').textContent = 'Approval rejected (' + r.status + '): ' + (r.body.error || r.body.message || 'failed');
  } else {
    $('result').textContent = 'Order approved: ' + window.currentOrder.order_id;
  }
  await load(window.currentOrder.order_id); await refreshDashboard();
  busy($('approve'), false);
};
$('execute').onclick = async () => {
  if (!window.currentOrder || $('execute').disabled) return;
  busy($('execute'), true);
  const r = await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`,
    {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'execute',idempotency_key:window.currentOrder.order_id})});
  if (r.status < 200 || r.status >= 300) {
    $('result').textContent = 'Execution blocked (' + r.status + '): ' + (r.body.error || r.body.message || 'failed');
  } else {
    $('result').textContent = 'Mock order executed: ' + (r.body.mock_transaction ? r.body.mock_transaction.txn_id : window.currentOrder.order_id);
  }
  await load(window.currentOrder.order_id); await refreshDashboard();
  busy($('execute'), false);
};
api('/api/v1/healthz').then(d => {
  const live = String(d.body.mode || '').toUpperCase() === 'LIVE';
  $('mode').textContent = live ? 'LIVE SIE' : 'SIMULATED — NOT SENT TO CUSTOMER';
  $('simulation-banner').style.display = live ? 'none' : 'block';
});
