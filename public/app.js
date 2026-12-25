const $ = (id) => document.getElementById(id);
let scanId;

async function post(url, data) {
  let res, body;
  try {
    res = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });
    body = await res.json();
  } catch { throw new Error('We could not reach the server. Check your connection and try again.'); }
  if (!res.ok) throw new Error(body.error);
  return body;
}

function wire(form, status, busyText, run) {
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const button = form.querySelector('button');
    button.disabled = true;
    status.textContent = busyText;
    try { await run(new FormData(form)); status.textContent = ''; } catch (err) { status.textContent = err.message; }
    button.disabled = false;
  });
}

// The server escapes everything it puts in this HTML.
function show(html) {
  $('report').innerHTML = html;
  $('report').focus({ preventScroll: true });
  $('report').scrollIntoView();
}

wire($('scan'), $('status'), 'Reading public records. This can take up to 45 seconds.', async (data) => {
  $('report').replaceChildren();
  $('unlock').hidden = true;
  const r = await post('/api/scan', { domain: data.get('domain') });
  scanId = r.id;
  show(r.html);
  $('unlock').hidden = false;
});

wire($('unlock'), $('unlock-status'), 'Opening the fix list.', async (data) => {
  const r = await post('/api/unlock', { id: scanId, email: data.get('email'), marketing: data.has('marketing') });
  $('unlock').hidden = true;
  show(r.html);
});
