document.documentElement.dataset.adapterMode = 'local';

const byId = (id) => document.getElementById(id);
const notice = byId('notice');

let currentUser = null;
async function initializeAuth() {
  try {
    const me = await api('/api/auth/me');
    currentUser = me.data;
    byId('auth-screen').hidden = true;
    byId('role-label').textContent = `${currentUser.role.toUpperCase()} · ${currentUser.email}`;
    byId('current-account').textContent = currentUser.email;
    if (currentUser.role === 'producer') {
      ['consumers','queues','logs','dlq','replay'].forEach((id) => { const node=byId(id); if(node) node.hidden=true; });
      document.querySelectorAll('.nav-item').forEach((link) => { if (['#consumers','#queues','#logs','#dlq','#replay'].includes(link.getAttribute('href'))) link.hidden=true; });
    } else if (currentUser.role === 'consumer') {
      ['publish','user-management'].forEach((id)=>{const node=byId(id);if(node)node.hidden=true;});
      document.querySelectorAll('.nav-item').forEach((link) => { if (link.getAttribute('href') === '#publish') link.hidden=true; });
    } else {
      byId('user-management').hidden = false;
      await refreshUsers();
    }
    document.querySelector('.app-shell').hidden = false;
    await refreshAll();
  } catch {
    byId('auth-screen').hidden = false;
    document.querySelector('.app-shell').hidden = true;
  }
}

async function refreshUsers() {
  const response = await api('/api/admin/users');
  fillRows(byId('user-rows'), response.data, 5, (row,user) => {
    cell(row,user.email);cell(row,user.role);cell(row,user.assigned_consumer);cell(row,user.active ? 'Yes' : 'No');
    const action=document.createElement('td'); const button=document.createElement('button');
    button.className='small-button';button.type='button';button.textContent=user.active?'Deactivate':'Activate';
    button.addEventListener('click',async()=>{try{await api(`/api/admin/users/${user.id}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({role:user.role,assigned_consumer:user.assigned_consumer,active:!user.active})});await refreshUsers();}catch(error){notice.textContent=error.message;}});
    action.append(button);row.append(action);
  });
}

async function refreshPublishedEvents() {
  if (currentUser?.role !== 'producer') return;
  const result = await api('/api/events');
  let section = byId('producer-events');
  if (!section) {
    section = document.createElement('section'); section.id = 'producer-events'; section.className = 'content-section';
    section.innerHTML = '<div class="section-heading"><div><h2>My published events</h2><p>Events created by this Producer account.</p></div></div><div class="table-wrap"><table><thead><tr><th>Event ID</th><th>Type</th><th>Timestamp</th></tr></thead><tbody id="producer-event-rows"></tbody></table></div>';
    byId('publish').after(section);
  }
  fillRows(byId('producer-event-rows'), result.data, 3, (row,event) => { cell(row,event.eventId);cell(row,event.eventType);cell(row,event.timestamp); });
}

byId('login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form=event.currentTarget; const message=byId('auth-message');
  try { await api('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(form)))}); await initializeAuth(); }
  catch(error){message.textContent=error.message;}
});
byId('register-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const message=byId('auth-message');
  try { await api('/api/auth/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(event.currentTarget)))}); message.textContent='Producer account created. Sign in to continue.'; }
  catch(error){message.textContent=error.message;}
});
byId('logout-button').addEventListener('click', async()=>{await api('/api/auth/logout',{method:'POST'});window.location.reload();});
byId('user-form').addEventListener('submit',async(event)=>{event.preventDefault();const data=Object.fromEntries(new FormData(event.currentTarget));try{await api('/api/admin/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...data,role:'consumer'})});event.currentTarget.reset();await refreshUsers();}catch(error){notice.textContent=error.message;}});

const eventExamples = {
  OrderCreated: { orderId: 'ORD501', customerId: 'CUS101', amount: 2500, currency: 'INR' },
  PaymentCompleted: { paymentId: 'PAY501', orderId: 'ORD501', amount: 2500, currency: 'INR' },
  PaymentFailed: { paymentId: 'PAY501', orderId: 'ORD501', reason: 'Card declined', customerId: 'CUS101' },
  OrderCancelled: { orderId: 'ORD501', reason: 'Customer requested cancellation', customerId: 'CUS101' },
};

byId('event-type').addEventListener('change', (event) => {
  const version = byId('schema-version');
  version.replaceChildren(new Option('1.0', '1.0'));
  if (event.target.value === 'OrderCreated') version.add(new Option('2.0', '2.0'));
  byId('publish-form').elements.detail.value = JSON.stringify(eventExamples[event.target.value], null, 2);
});

byId('publish-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const result = byId('publish-result');
  const values = new FormData(form);
  let detail;
  try { detail = JSON.parse(values.get('detail')); }
  catch { result.textContent = 'Detail must be valid JSON.'; return; }
  result.textContent = 'Validating and publishing…';
  try {
    const response = await fetch('/api/events', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ eventType: values.get('eventType'), schemaVersion: values.get('schemaVersion'),
        source: values.get('source'), detail }),
    });
    result.textContent = JSON.stringify(await response.json(), null, 2);
    if (response.ok) await refreshAll();
  } catch (error) { result.textContent = `Publication failed: ${error.message}`; }
});

function cell(row, value) {
  const item = document.createElement('td');
  item.textContent = value == null || value === '' ? '—' : String(value);
  row.append(item);
  return item;
}

function emptyRow(target, count, message) {
  const row = document.createElement('tr');
  const item = document.createElement('td');
  item.colSpan = count;
  item.className = 'empty-cell';
  item.textContent = message;
  row.append(item);
  target.replaceChildren(row);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || body.message || `Request failed (${response.status})`);
  return body;
}

function fillRows(target, records, count, render) {
  target.replaceChildren();
  if (!records.length) return emptyRow(target, count, 'No records available.');
  records.forEach((record) => {
    const row = document.createElement('tr');
    render(row, record);
    target.append(row);
  });
}

async function refreshConsumers() {
  const [consumers, stats] = await Promise.all([api('/api/consumers'), api('/api/consumers/stats')]);
  fillRows(byId('consumer-rows'), consumers.data, 7, (row, item) => {
    cell(row, item.consumer); cell(row, item.queue); cell(row, item.status);
    cell(row, item.total); cell(row, item.successful); cell(row, item.failed);
    const action = document.createElement('td');
    const button = document.createElement('button');
    button.className = 'small-button'; button.type = 'button'; button.textContent = 'Process queue';
    button.addEventListener('click', async () => {
      button.disabled = true;
      try { await api(`/api/consumers/${encodeURIComponent(item.consumer)}/process`, { method: 'POST' }); await refreshAll(); }
      catch (error) { notice.textContent = error.message; }
      finally { button.disabled = false; }
    });
    action.append(button); row.append(action);
  });
  const data = stats.data;
  byId('metric-total').textContent = data.total_events_processed;
  byId('metric-success').textContent = data.successful_processing_count;
  byId('metric-failed').textContent = data.failed_processing_count;
  byId('metric-awaiting').textContent = data.events_awaiting_processing ?? 'Unavailable';
  if (currentUser?.role === 'consumer') {
    const result = await api(`/api/consumers/${encodeURIComponent(currentUser.assigned_consumer)}/events`);
    let section = byId('assigned-events');
    if (!section) {
      section = document.createElement('section'); section.id='assigned-events'; section.className='content-section';
      section.innerHTML='<div class="section-heading"><div><h2>Events for my queue</h2><p>Archived events routed to your assigned consumer.</p></div></div><div class="table-wrap"><table><thead><tr><th>Event ID</th><th>Type</th><th>Schema</th><th>Archived</th></tr></thead><tbody id="assigned-event-rows"></tbody></table></div>';
      byId('consumers').after(section);
    }
    fillRows(byId('assigned-event-rows'),result.data,4,(row,item)=>{cell(row,item.event_id);cell(row,item.event_type);cell(row,item.schema_version);cell(row,item.archived_at);});
  }
}

async function refreshLogs(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => { if (value) params.set(key, value); });
  const result = await api(`/api/processing-logs?${params}`);
  fillRows(byId('log-rows'), result.data, 7, (row, item) => {
    cell(row, item.event_id); cell(row, item.event_type); cell(row, item.consumer_name);
    cell(row, item.status); cell(row, item.attempt_number); cell(row, item.received_at); cell(row, item.error_message);
  });
}

async function refreshQueues() {
  const result = await api('/api/queues');
  fillRows(byId('queue-rows'), result.data, 4, (row, item) => {
    cell(row, item.queueName); cell(row, item.pendingMessages); cell(row, item.inFlightMessages);
    const action = document.createElement('td');
    const button = document.createElement('button'); button.className = 'small-button'; button.type = 'button'; button.textContent = 'Process';
    button.disabled = !['order_processing_queue', 'delivery_queue', 'notification_queue', 'cancellation_queue'].includes(item.queueName);
    button.addEventListener('click', async () => {
      try { await api(`/api/queues/${encodeURIComponent(item.queueName)}/process`, { method: 'POST' }); await refreshAll(); }
      catch (error) { notice.textContent = error.message; }
    });
    action.append(button); row.append(action);
  });
}

async function showEvent(eventId) {
  const result = await api(`/api/archive/${encodeURIComponent(eventId)}`);
  byId('event-payload').textContent = JSON.stringify(JSON.parse(result.data.payload), null, 2);
  byId('event-dialog').showModal();
}

async function refreshArchive() {
  const result = await api('/api/archive');
  fillRows(byId('archive-rows'), result.data, 6, (row, item) => {
    cell(row, item.event_id); cell(row, item.event_type); cell(row, item.schema_version); cell(row, item.source); cell(row, item.archived_at);
    const action = document.createElement('td');
    const inspect = document.createElement('button');
    inspect.className = 'small-button'; inspect.type = 'button'; inspect.textContent = 'Inspect';
    inspect.addEventListener('click', () => showEvent(item.event_id).catch((error) => { notice.textContent = error.message; }));
    const replay = document.createElement('button');
    replay.className = 'small-button'; replay.type = 'button'; replay.textContent = 'Replay';
    replay.addEventListener('click', async () => {
      replay.disabled = true;
      try { await api(`/api/replay/${encodeURIComponent(item.event_id)}`, { method: 'POST' }); await refreshAll(); }
      catch (error) { notice.textContent = error.message; }
      finally { replay.disabled = false; }
    });
    action.append(inspect, replay); row.append(action);
  });
}

async function refreshDlq() {
  const result = await api('/api/dlq');
  fillRows(byId('dlq-rows'), result.data, 7, (row, item) => {
    cell(row, item.event_id); cell(row, item.event_type); cell(row, item.consumer_name); cell(row, item.retry_count);
    cell(row, item.error_message); cell(row, item.failed_at);
    const action = document.createElement('td'); const button = document.createElement('button');
    button.className = 'small-button'; button.type = 'button'; button.textContent = 'Replay';
    button.addEventListener('click', async () => {
      button.disabled = true;
      try { await api(`/api/replay/${encodeURIComponent(item.event_id)}`, { method: 'POST' }); await refreshAll(); }
      catch (error) { notice.textContent = error.message; }
      finally { button.disabled = false; }
    });
    action.append(button); row.append(action);
  });
}

async function refreshReplayLogs() {
  const result = await api('/api/replay/logs');
  fillRows(byId('replay-rows'), result.data, 5, (row, item) => {
    cell(row, item.event_id); cell(row, item.replayed_by); cell(row, item.replayed_at); cell(row, item.replay_status); cell(row, item.message);
  });
}

async function refreshAll() {
  notice.textContent = 'Refreshing local event mesh data…';
  try {
    if (currentUser?.role === 'administrator' || currentUser?.role === 'consumer') {
      await Promise.all([refreshConsumers(), refreshQueues(), refreshLogs(), refreshArchive(), refreshDlq(), refreshReplayLogs()]);
    } else {
      await Promise.all([refreshLogs(), refreshArchive(), refreshDlq(), refreshReplayLogs(), refreshPublishedEvents()]);
    }
    notice.textContent = 'Data loaded from the local SQLite database and Member 2 queues.';
  } catch (error) {
    notice.textContent = `Could not load data: ${error.message}`;
  }
}

byId('refresh-button').addEventListener('click', refreshAll);
byId('log-filters').addEventListener('submit', (event) => {
  event.preventDefault();
  const data = new FormData(event.currentTarget);
  refreshLogs(Object.fromEntries(data.entries())).catch((error) => { notice.textContent = error.message; });
});
byId('close-dialog').addEventListener('click', () => byId('event-dialog').close());
initializeAuth();
