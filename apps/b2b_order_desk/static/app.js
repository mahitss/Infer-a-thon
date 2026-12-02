const $ = (id) => document.getElementById(id);
async function api(path, options) { const r = await fetch(path, options); return r.json(); }
async function refresh() {
  const data = await api('/api/v1/orders');
  const rows = data.orders.map(o => `<tr><td>${o.order_id}</td><td>${o.customer_id || '-'}</td><td>${o.decision}</td><td>${o.processing_status || '-'}</td><td>${o.transaction_status}</td></tr>`).join('');
  $('orders').innerHTML = '<tr><th>Order</th><th>Customer</th><th>Decision</th><th>Extraction</th><th>Status</th></tr>' + rows;
}
async function load(id) {
  const txn = await api(`/api/v1/orders/${id}/transaction`);
  $('transaction').textContent = JSON.stringify(txn, null, 2);
  const trace = await api(`/api/v1/orders/${id}/trace`);
  $('trace').textContent = JSON.stringify(trace.trace, null, 2);
  window.currentOrder = txn;
}
$('refresh').onclick = refresh;
$('submit').onclick = async () => {
  const text = $('text').value;
  const body = { filename: 'order.txt', content_b64: btoa(unescape(encodeURIComponent(text))),
    channel: $('channel').value, language: $('language').value, sender: $('sender').value,
    sender_ref: $('sender').value, text: text, allow_partial: false };
  const result = await api('/api/v1/orders', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  $('result').textContent = JSON.stringify(result, null, 2);
  await refresh(); if (result.order_id) await load(result.order_id);
};
$('approve').onclick = async () => { if(!window.currentOrder) return;
  await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'approve',actor:'operator'})});
  await load(window.currentOrder.order_id); };
$('execute').onclick = async () => { if(!window.currentOrder) return;
  await api(`/api/v1/orders/${window.currentOrder.order_id}/approvals`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'execute',actor:'operator',idempotency_key:window.currentOrder.order_id})});
  await load(window.currentOrder.order_id); };
api('/api/v1/healthz').then(d => $('mode').textContent = d.mode);
refresh();
