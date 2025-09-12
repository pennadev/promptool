function qs(sel) { return document.querySelector(sel); }

function ts(ms) {
  const d = new Date(ms); return d.toLocaleTimeString();
}

async function getHealth() {
  return await chrome.runtime.sendMessage({ source: 'llmpb-popup', type: 'GET_HEALTH' });
}

function renderHealth(h) {
  const native = qs('#native');
  native.textContent = h.health.nativeConnected ? 'connected' : (h.health.lastError || 'disconnected');
  native.className = 'pill ' + (h.health.nativeConnected ? 'ok' : 'bad');

  const tab = h.activeTab ? `${h.activeTab.id} · ${h.activeTab.url}` : '—';
  qs('#tab').textContent = tab;

  const tf = h.health.targetFrames || {}; const frame = h.activeTab ? tf[h.activeTab.id] : undefined;
  qs('#frame').textContent = frame != null ? String(frame) : '—';

  qs('#size').textContent = (h.health.lastAssemblyTotal || 0) + ' chars';

  const events = qs('#events'); events.innerHTML = '';
  (h.health.events || []).slice().reverse().forEach(e => {
    const div = document.createElement('div');
    div.className = 'evt';
    div.textContent = `[${ts(e.ts)}] ${e.msg}` + (e.payload ? ' ' + JSON.stringify(e.payload) : '');
    events.appendChild(div);
  });
}

async function refresh() {
  try {
    const h = await getHealth();
    if (h && h.ok) renderHealth(h);
  } catch (e) {
    console.error('health error', e);
  }
}

document.addEventListener('DOMContentLoaded', () => {
  refresh();
  qs('#btnPing').addEventListener('click', async () => {
    await chrome.runtime.sendMessage({ source: 'llmpb-popup', type: 'PING_ACTIVE' });
    refresh();
  });
  qs('#btnInject').addEventListener('click', async () => {
    await chrome.runtime.sendMessage({ source: 'llmpb-popup', type: 'INJECT_ACTIVE' });
    refresh();
  });
  qs('#btnClaim').addEventListener('click', async () => {
    await chrome.runtime.sendMessage({ source: 'llmpb-popup', type: 'CLAIM_ACTIVE' });
    refresh();
  });
  qs('#btnClear').addEventListener('click', async () => {
    await chrome.runtime.sendMessage({ source: 'llmpb-popup', type: 'CLEAR_EVENTS' });
    refresh();
  });
});

