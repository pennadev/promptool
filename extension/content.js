// Content script for AI Studio: receives prompt messages and (M1) logs them.
// Future: implement composer fill/send using selectors from AISTUDIO_ADAPTER_GUIDE.md

function isAistudio() {
  return location.hostname.includes('aistudio.google.com');
}

if (typeof window.__llmpb_busy === 'undefined') window.__llmpb_busy = false;
if (typeof window.__llmpb_last_sig === 'undefined') window.__llmpb_last_sig = null;
if (typeof window.__llmpb_streaming === 'undefined') window.__llmpb_streaming = false;

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.source !== 'llmpb' || !isAistudio()) return;
  const payload = msg.payload || {};
  const type = (payload.type || '').toUpperCase();
  if (type === 'PING') {
    try { diag('pong'); } catch (e) {}
    sendResponse({ type: 'PONG' });
    return true;
  }
  if (type === 'CLAIM') {
    // Score this frame for handling prompts
    let score = 0;
    const hasComposer = !!qs('ms-prompt-input-wrapper ms-autosize-textarea > textarea.textarea');
    if (hasComposer) score = 3;
    else {
      const hasAnswerBits = !!(qs('ms-code-block pre, ms-code-block code') || qs('ms-text-chunk'));
      if (hasAnswerBits) score = 2;
      else if (qsa('ms-chat-turn .chat-turn-container.model').length) score = 1;
    }
    sendResponse({ type: 'CLAIM_OK', score, url: location.href });
    return true;
  }
  if (type === 'PROMPT_BEGIN') {
    console.debug('[LLMPB] Prompt begin');
    // no-op for single-message M1
  } else if (type === 'PROMPT_END') {
    const prompt = payload.content || '';
    const sig = prompt.length + ':' + (prompt.slice(0, 64) || '');
    if (window.__llmpb_busy) { diag('skip: busy'); return; }
    if (window.__llmpb_last_sig === sig) { diag('skip: duplicate'); return; }
    window.__llmpb_last_sig = sig;
    window.__llmpb_busy = true;
    console.debug('[LLMPB] Prompt received. Length:', prompt.length);
    diag('prompt received', { length: prompt.length, url: location.href });
    const baseline = qsa('ms-chat-turn .chat-turn-container.model').length;
    diag('baseline model turns', { count: baseline });
    fillAndSend(prompt).then(() => {
      diag('composer sent');
      window.__llmpb_streaming = true;
      beginStreaming(baseline);
    }).catch(err => {
      console.warn('[LLMPB] fillAndSend failed', err);
      // Let app know
      const msg = String(err || '');
      if (!window.__llmpb_streaming) {
        postUpstream({ type: 'ERROR', error: msg });
      }
      diag('fillAndSend error', { error: msg });
      window.__llmpb_busy = false;
    });
  }
});

// (Optional) Send a handshake/log once loaded
try {
  chrome.runtime.sendMessage({ source: 'llmpb-content', type: 'READY' });
} catch (e) {}

// --- Helpers ---
function postUpstream(obj) {
  try {
    chrome.runtime.sendMessage({ source: 'llmpb', upstream: obj });
  } catch (e) {}
}

function diag(message, payload) {
  postUpstream({ type: 'DIAG', component: 'content', msg: message, payload });
}

function qs(sel, root = document) {
  return root.querySelector(sel);
}

function qsa(sel, root = document) {
  return Array.from(root.querySelectorAll(sel));
}

async function waitFor(fn, timeoutMs = 5000, pollMs = 100) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    (function poll() {
      try {
        const val = fn();
        if (val) return resolve(val);
      } catch (e) {}
      if (Date.now() - start > timeoutMs) return reject(new Error('waitFor timeout'));
      setTimeout(poll, pollMs);
    })();
  });
}

async function fillAndSend(prompt) {
  const textarea = await waitFor(() => qs('ms-prompt-input-wrapper ms-autosize-textarea > textarea.textarea'));
  diag('composer found');
  let run = qs('ms-prompt-input-wrapper ms-run-button > button.run-button[aria-label="Run"]');

  // Focus and set value via property setter
  textarea.focus();
  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set;
  if (setter) setter.call(textarea, prompt);
  else textarea.value = prompt;
  textarea.dispatchEvent(new Event('input', { bubbles: true }));
  textarea.dispatchEvent(new Event('change', { bubbles: true }));

  // Try to enable run; small wait, then fallback to Ctrl+Enter
  const enabled = await waitFor(() => {
    run = run || qs('ms-prompt-input-wrapper ms-run-button > button.run-button[aria-label="Run"]');
    return run && !run.hasAttribute('disabled') && run.getAttribute('aria-disabled') === 'false';
  }, 1000, 100).catch(() => false);

  if (enabled && run) {
    diag('run enabled');
    run.click();
    return;
  }

  // Fallback: synthesize Ctrl+Enter
  diag('fallback ctrl+enter');
  const evInit = { key: 'Enter', code: 'Enter', ctrlKey: true, bubbles: true, cancelable: true };
  textarea.dispatchEvent(new KeyboardEvent('keydown', evInit));
  textarea.dispatchEvent(new KeyboardEvent('keyup', evInit));
}

let lastText = '';

function collectText(contentRoot) {
  // Explicit route: prefer code blocks (often the bulk answer)
  const codePref = qsa('ms-code-block pre, ms-code-block code', contentRoot)
    .filter(el => !el.closest('ms-thought-chunk'))
    .map(el => el.innerText.trim())
    .filter(Boolean);
  if (codePref.length) return codePref.join('\n\n');

  // Preferred extraction for prose answers
  let pieces = qsa('ms-prompt-chunk ms-text-chunk', contentRoot).filter(el => !el.closest('ms-thought-chunk'));
  let text = pieces.map(el => el.innerText).join('\n').trim();

  // Fallbacks for DOM drift
  if (!text) {
    pieces = qsa('ms-prompt-chunk ms-cmark-node', contentRoot).filter(el => !el.closest('ms-thought-chunk'));
    text = pieces.map(el => el.innerText).join('\n').trim();
  }
  if (!text) {
    const genericCode = qsa('pre, code', contentRoot).map(el => el.innerText.trim()).filter(Boolean);
    text = genericCode.join('\n\n');
  }
  if (!text) {
    try {
      const clone = contentRoot.cloneNode(true);
      clone.querySelectorAll('ms-thought-chunk, .author-label, .turn-information').forEach(n => n.remove());
      text = clone.innerText.trim();
    } catch (e) {
      text = contentRoot.innerText.trim();
    }
  }
  return text;
}

function lockNewModelTurn(prevCount, timeoutMs = 6000) {
  return new Promise(resolve => {
    const start = Date.now();
    const check = () => {
      const turns = qsa('ms-chat-turn .chat-turn-container.model');
      // Prefer a turn with visible answer chunks (exclude thought-chunk)
      let answerTurn = null;
      for (let i = turns.length - 1; i >= 0; i--) {
        const t = turns[i];
        const root = qs('.turn-content', t) || t;
        const candidates = Array.from(root.querySelectorAll('ms-code-block pre, ms-code-block code, ms-text-chunk, pre, code'));
        const hasAnswer = candidates.some(el => !el.closest('ms-thought-chunk'));
        if (hasAnswer) { answerTurn = t; break; }
      }
      if (answerTurn && (!prevCount || turns.indexOf(answerTurn) >= prevCount)) {
        const now = turns.length;
        diag('answer turn detected', { prev: prevCount, now });
        resolve(answerTurn);
        return;
      }
      if (Date.now() - start > timeoutMs) {
        // As a last resort, take the latest model turn
        diag('fallback lock last model turn', { now: turns.length });
        resolve(turns[turns.length - 1] || null);
        return;
      }
      setTimeout(check, 100);
    };
    check();
  });
}

function beginStreaming(prevCount) {
  diag('streaming begin');
  lockNewModelTurn(prevCount).then(turn => {
    if (!turn) { diag('no model turn to stream'); window.__llmpb_busy = false; window.__llmpb_streaming = false; return; }
    const contentRoot = qs('.turn-content', turn);
    if (!contentRoot) { diag('no turn-content'); window.__llmpb_busy = false; window.__llmpb_streaming = false; return; }
    lastText = '';
    let quietTimer = null;
    let maxTimer = setTimeout(() => {
      if (lastText.length > 0) {
        postUpstream({ type: 'STREAM_COMPLETE', content: lastText });
        diag('stream complete (max timeout)', { total: lastText.length });
      } else {
        diag('stream max timeout with no content');
      }
      mo.disconnect();
      window.__llmpb_busy = false;
      window.__llmpb_streaming = false;
    }, 45000);
    const flush = () => {
      const text = collectText(contentRoot);
      if (text.length > lastText.length) {
        const delta = text.slice(lastText.length);
        postUpstream({ type: 'STREAM_DELTA', content: delta });
        if (text.length % 2000 < delta.length) diag('stream delta', { total: text.length, lastDelta: delta.length });
        lastText = text;
      }
      if (quietTimer) clearTimeout(quietTimer);
      if (lastText.length > 0) {
        quietTimer = setTimeout(() => {
          postUpstream({ type: 'STREAM_COMPLETE', content: lastText });
          diag('stream complete', { total: lastText.length });
          clearTimeout(maxTimer);
          mo.disconnect();
          window.__llmpb_busy = false;
          window.__llmpb_streaming = false;
        }, 1800);
      }
    };
    const mo = new MutationObserver(flush);
    mo.observe(contentRoot, { subtree: true, childList: true, characterData: true });
    // initial flush in case content is already present
    flush();
  });
}
