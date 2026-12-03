let sessionId = null; // in-memory only; never persisted
const $ = (id) => document.getElementById(id);
async function api(path, options = {}) {
  const headers = options.headers || {};
  if (sessionId) headers['Authorization'] = 'Bearer ' + sessionId;
  const r = await fetch(path, {...options, headers});
  return {status: r.status, body: await r.json()};
}
async function refresh() {
  const r = await api('/api/v1/orders');
  if (r.status !== 200) return;
  const table = $('orders');
  table.replaceChildren();
  const head = document.createElement('tr');
  ['Order','Customer','Decision','Extraction','Status'].forEach(h => {
    const th = document.createElement('th'); th.textContent = h; head.appendChild(th);
  });
  table.appendChild(head);
  r.body.orders.forEach(o => {
    const tr = document.createElement('tr');
    [o.order_id, o.customer_id || '-', o.decision, o.processing_status || '-', o.transaction_status]
      .forEach(v => { const td = document.createElement('td'); td.textContent = String(v); tr.appendChild(td); });
    table.appendChild(tr);
  });
}
async function load(id) {
  const txn = await api(`/api/v1/orders/${id}/transaction`);
  $('transaction').textContent = JSON.stringify(txn.body, null, 2);
  const trace = await api(`/api/v1/orders/${id}/trace`);
  $('trace').textContent = JSON.stringify(trace.body.trace, null, 2);
  window.currentOrder = txn.body;
}
$('loginBtn').onclick = async () => {
  const r = await api('/api/v1/auth/login', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({token: $('token').value})});
  $('token').value = '';
  $('loginResult').textContent = r.status === 200 ? 'Signed in: ' + r.body.role : 'Login failed: ' + r.body.error;
  if (r.status === 200) { sessionId = r.body.session_id; refresh(); }
};
$('logout').onclick = async () => {
  if (sessionId) await api('/api/v1/auth/logout', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
  sessionId = null; window.currentOrder = null; $('transaction').textContent = ''; $('orders').replaceChildren();
};
$('refresh').onclick = refresh;
$('submit').onclick = async () => {
  const text = $('text').value;
  const body = {filename:'order.txt', content_b64:btoa(unescape(encodeURIComponent(text))),
    channel:$('channel').value, language:$('language').value, sender_ref:$('sender').value,
    text:text, allow_partial:false};
  const result = await api('/api/v1/orders', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  $('result').textContent = JSON.stringify(result.body, null, 2);
  if (result.status === 201) { await refresh(); await load(result.body.order_id); }
};
$('approve').onclick = async () => { if(!window.currentOrder) return;
  await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'approve'})});
  await load(window.currentOrder.order_id); };
$('execute').onclick = async () => { if(!window.currentOrder) return;
  await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'execute',idempotency_key:window.currentOrder.order_id})});
  await load(window.currentOrder.order_id); };
api('/api/v1/healthz').then(d => {
  const live = String(d.body.mode || '').toUpperCase() === 'LIVE';
  $('mode').textContent = live ? 'LIVE SIE' : 'SIMULATED — NOT SENT TO CUSTOMER';
  $('simulation-banner').style.display = live ? 'none' : 'block';
});
