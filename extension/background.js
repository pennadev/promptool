// MV3 service worker: connect to native host and relay messages to content scripts
const HOST_NAME = 'com.llmpb.bridge';
let nativePort = null;
let reconnectTimer = null;
// tabId -> frameId selected to handle prompts
const targetFrames = new Map();

const health = {
  nativeConnected: false,
  lastError: null,
  lastAssemblyTotal: 0,
  targetFrames: {},
  events: [],
};

function addEvent(msg, payload) {
  const evt = { ts: Date.now(), msg, payload: payload ?? null };
  health.events.push(evt);
  if (health.events.length > 200) health.events.shift();
}

function connectNative() {
  try {
    nativePort = chrome.runtime.connectNative(HOST_NAME);
    nativePort.onMessage.addListener(onNativeMessage);
    nativePort.onDisconnect.addListener(() => {
      const err = chrome.runtime.lastError ? chrome.runtime.lastError.message : null;
      health.nativeConnected = false;
      health.lastError = err || null;
      diag('native disconnect', err ? { error: err } : undefined);
      nativePort = null;
      // Try to reconnect periodically
      if (!reconnectTimer) {
        reconnectTimer = setInterval(() => {
          if (!nativePort) {
          	diag('attempt reconnect');
            connectNative();
          } else {
            clearInterval(reconnectTimer);
            reconnectTimer = null;
          }
        }, 3000);
      }
    });
    // Send handshake to host/app
    nativePort.postMessage({ type: 'HANDSHAKE', source: 'extension' });
    health.nativeConnected = true;
    diag('native connected');
  } catch (e) {
    console.error('connectNative failed', e);
    diag('native connect error', { error: String(e) });
  }
}

let assembly = '';

function onNativeMessage(msg) {
  const type = (msg?.type || '').toUpperCase();
  if (type === 'CAPABILITIES') {
    console.log('App capabilities:', msg);
    diag('capabilities received', { msg });
    return;
  }
  if (type === 'PROMPT_BEGIN') {
    assembly = '';
    diag('recv PROMPT_BEGIN');
    // Pre-claim a single content frame to avoid races
    (async () => {
      const tab = await selectAistudioTab();
      if (!tab) return;
      const frameId = await claimFrame(tab.id);
      if (frameId != null) {
        targetFrames.set(tab.id, frameId);
        diag('claimed frame', { tabId: tab.id, frameId });
      } else {
        diag('claim failed');
      }
    })();
    return;
  }
  if (type === 'PROMPT_CHUNK') {
    const piece = msg?.content || '';
    assembly += piece;
    if (assembly.length % 500000 < piece.length) {
      diag('chunk appended', { total: assembly.length, last: piece.length });
    }
    return;
  }
  if (type === 'PROMPT_END') {
    // Forward a single consolidated message to the AI Studio tab
    forwardToAistudio({ type: 'PROMPT_END', content: assembly });
    health.lastAssemblyTotal = assembly.length;
    diag('forward PROMPT_END', { total: assembly.length });
    assembly = '';
    return;
  }
  // Stream messages may be sent from content to app via native host
}

async function forwardToAistudio(payload) {
  const tab = await selectAistudioTab();
  if (!tab) return;

  // Ensure site access granted for this origin
  const origin = new URL(tab.url).origin + '/*';
  try {
    const has = await chrome.permissions.contains({ origins: [origin] });
    if (!has) {
      const granted = await chrome.permissions.request({ origins: [origin] });
      diag('site access ' + (granted ? 'granted' : 'denied'), { origin });
      if (!granted) return;
    }
  } catch (e) {
    diag('permissions check failed', { error: String(e), origin });
  }

  // Ping to verify content is alive; if not, inject and retry
  const frameId = targetFrames.get(tab.id) ?? null;
  const ok = await pingTab(tab.id, frameId);
  if (!ok) {
    try {
      if (frameId != null) {
        await chrome.scripting.executeScript({ target: { tabId: tab.id, frameIds: [frameId] }, files: ['content.js'] });
        diag('content injected via scripting', { tabId: tab.id, frameId });
      } else {
        await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ['content.js'] });
        diag('content injected via scripting', { tabId: tab.id });
      }
    } catch (e) {
      diag('inject failed', { error: String(e) });
    }
  }

  const ok2 = ok || await pingTab(tab.id, frameId);
  if (!ok2) {
    diag('ping failed; receiving end still missing', { tabId: tab.id, url: tab.url });
    return;
  }

  try {
    if (frameId != null) {
      await chrome.tabs.sendMessage(tab.id, { source: 'llmpb', payload }, { frameId });
    } else {
      await chrome.tabs.sendMessage(tab.id, { source: 'llmpb', payload });
    }
    diag('forwarded to tab', { tabId: tab.id, url: tab.url, type: payload?.type, frameId });
  } catch (e) {
    console.warn('final sendMessage failed', e);
    diag('final sendMessage failed', { error: String(e) });
  }
}

async function selectAistudioTab() {
  // Active tab first
  let [active] = await chrome.tabs.query({ active: true, currentWindow: true, url: '*://aistudio.google.com/*' });
  const all = await chrome.tabs.query({ url: '*://aistudio.google.com/*' });
  diag('tab scan', { active: active?.id, total: all.length, urls: all.slice(0, 5).map(t => t.url) });
  return active || all[0] || null;
}

async function pingTab(tabId, frameId = null) {
  try {
    const res = await (frameId != null
      ? chrome.tabs.sendMessage(tabId, { source: 'llmpb', payload: { type: 'PING' } }, { frameId })
      : chrome.tabs.sendMessage(tabId, { source: 'llmpb', payload: { type: 'PING' } }));
    const ok = res && res.type === 'PONG';
    diag('ping', { tabId, frameId, ok });
    return ok;
  } catch (e) {
    diag('ping failed', { tabId, frameId, error: String(e) });
    return false;
  }
}

// Proactively inject on navigation to improve first-send success
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status === 'complete' && tab.url && tab.url.startsWith('https://aistudio.google.com/')) {
    try {
      await chrome.scripting.executeScript({ target: { tabId, allFrames: true }, files: ['content.js'] });
      targetFrames.delete(tabId);
      diag('content injected onUpdated', { tabId, url: tab.url });
    } catch (e) {
      diag('onUpdated inject failed', { error: String(e) });
    }
  }
});

async function claimFrame(tabId) {
  try {
    const frames = await chrome.webNavigation.getAllFrames({ tabId });
    diag('claim frames', { tabId, count: frames.length });
    const responses = await Promise.all(frames.map(async f => {
      try {
        const res = await chrome.tabs.sendMessage(tabId, { source: 'llmpb', payload: { type: 'CLAIM' } }, { frameId: f.frameId });
        return { frameId: f.frameId, score: res && typeof res.score === 'number' ? res.score : 0, url: f.url };
      } catch (e) {
        return { frameId: f.frameId, score: 0, url: f.url };
      }
    }));
    responses.sort((a, b) => b.score - a.score);
    const winner = responses[0];
    diag('claim results', { winner, top3: responses.slice(0, 3) });
    if (winner && winner.score > 0) return winner.frameId;
    return null;
  } catch (e) {
    diag('claim error', { error: String(e) });
    return null;
  }
}

chrome.runtime.onInstalled.addListener(connectNative);
chrome.runtime.onStartup.addListener(connectNative);
// Attempt early connection as well
connectNative();

// Receive upstream messages from content script and forward to native host
chrome.runtime.onMessage.addListener((msg, sender, _sendResponse) => {
  if (msg && msg.type === 'READY' && (msg.source === 'llmpb-content')) {
    diag('content READY', { tabId: sender?.tab?.id, url: sender?.tab?.url });
  }
  if (msg && msg.source === 'llmpb' && msg.upstream) {
    if (!nativePort) {
      console.warn('No nativePort; dropping upstream message');
      diag('drop upstream; no nativePort');
      return;
    }
    try {
      nativePort.postMessage(msg.upstream);
      // Also log diagnostics
      if ((msg.upstream?.type || '').toUpperCase() === 'DIAG') {
        diag('DIAG upstream', msg.upstream);
      }
    } catch (e) {
      console.error('nativePort.postMessage failed', e);
      diag('native postMessage failed', { error: String(e) });
    }
  }
});

// Health API for popup
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || msg.source !== 'llmpb-popup') return;
  (async () => {
    try {
      if (msg.type === 'GET_HEALTH') {
        const tab = await selectAistudioTab();
        health.targetFrames = Object.fromEntries(targetFrames.entries());
        sendResponse({ ok: true, health, activeTab: tab });
      } else if (msg.type === 'PING_ACTIVE') {
        const tab = await selectAistudioTab();
        const ok = tab ? await pingTab(tab.id) : false;
        sendResponse({ ok, tab });
      } else if (msg.type === 'INJECT_ACTIVE') {
        const tab = await selectAistudioTab();
        if (tab) {
          await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ['content.js'] });
          sendResponse({ ok: true, tab });
        } else sendResponse({ ok: false });
      } else if (msg.type === 'CLAIM_ACTIVE') {
        const tab = await selectAistudioTab();
        if (tab) {
          const frameId = await claimFrame(tab.id);
          if (frameId != null) targetFrames.set(tab.id, frameId);
          sendResponse({ ok: frameId != null, tab, frameId });
        } else sendResponse({ ok: false });
      } else if (msg.type === 'CLEAR_EVENTS') {
        health.events = [];
        sendResponse({ ok: true });
      }
    } catch (e) {
      sendResponse({ ok: false, error: String(e) });
    }
  })();
  return true; // async
});

function diag(message, payload) {
  try {
    addEvent(message, payload);
    if (nativePort) {
      nativePort.postMessage({ type: 'DIAG', component: 'background', msg: message, payload });
    }
  } catch (e) {}
}
