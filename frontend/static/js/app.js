document.documentElement.dataset.adapterMode = 'local';

const eventType = document.getElementById('event-type');
const schemaVersion = document.getElementById('schema-version');
const detailsByType = {
  OrderCreated: { orderId: 'ORD501', customerId: 'CUS101', amount: 2500, currency: 'INR' },
  PaymentCompleted: { paymentId: 'PAY501', orderId: 'ORD501', amount: 2500, currency: 'INR' },
  PaymentFailed: { paymentId: 'PAY501', orderId: 'ORD501', reason: 'Card declined', customerId: 'CUS101' },
  OrderCancelled: { orderId: 'ORD501', reason: 'Customer requested cancellation', customerId: 'CUS101' },
};

eventType.addEventListener('change', () => {
  const supportsV2 = eventType.value === 'OrderCreated';
  schemaVersion.replaceChildren(new Option('1.0', '1.0'));
  if (supportsV2) schemaVersion.add(new Option('2.0', '2.0'));
  document.querySelector('#publish-form [name="detail"]').value = JSON.stringify(detailsByType[eventType.value], null, 2);
});

document.getElementById('publish-form').addEventListener('submit', async (submitEvent) => {
  submitEvent.preventDefault();
  const form = submitEvent.currentTarget;
  const output = document.getElementById('publish-result');
  const values = new FormData(form);
  let detail;
  try { detail = JSON.parse(values.get('detail')); }
  catch { output.textContent = 'Validation failed: Detail JSON is not valid JSON.'; return; }
  const payload = {
    eventType: values.get('eventType'), schemaVersion: values.get('schemaVersion'),
    source: values.get('source'), detail,
  };
  output.textContent = 'Validating and publishing…';
  try {
    const response = await fetch('/api/events', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    });
    const result = await response.json();
    output.textContent = JSON.stringify(result, null, 2);
  } catch (error) { output.textContent = `Publication request failed: ${error.message}`; }
});
