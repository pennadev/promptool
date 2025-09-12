# M1 Implementation Sprint Plan

## Objective
Deliver M1: send a prompt from the desktop app to a web LLM (ChatGPT adapter), receive the full response back into the app, and enable manual patch apply using the existing patch flow.

## Scope (M1)
- Single provider: ChatGPT web app.
- Full-request injection (no streaming UI in-app yet; accumulate and send on completion).
- Minimal Chat panel in the app (send, status, message box).
- Manual patch detection and apply via current `patch_parser` and patch dialog.
- Native Messaging as primary transport, clipboard-only fallback.

## Phases

### S0 – Foundations (1–2 days)
- Define protocol messages: handshake, prompt_begin/prompt_end, stream_complete, error.
- Scaffold Chrome MV3 extension: background service worker, content script injector, permissions for chat.openai.com.
- Scaffold Native Messaging host (local CLI bridge) and register host manifest for Chrome.
- Add `ChatController` skeleton in app and a minimal Chat panel in UI.
- Acceptance: app ⇄ extension handshake returns version/capabilities; status visible in UI.

### S1 – Prompt Send Path (1–2 days)
- Wire `ChatController` to compose prompt using `prompt_service` and enforce size guardrails.
- Implement chunking in the app (if needed) and reassembly in extension background.
- Build ChatGPT site adapter: locate input, focus, inject text, and trigger send.
- Add provider/tab targeting (single active tab acceptable for M1).
- Acceptance: clicking Send posts the exact prompt into ChatGPT and dispatches it.

### S2 – Response Capture Path (2 days)
- Content script: observe transcript container; collect assistant text until completion.
- Forward completion to background, then to native host, then to the app.
- App: render the full response in Chat panel; show timing and token estimate (optional).
- Acceptance: full assistant reply appears verbatim in the app after web completion.

### S3 – Patch Detection & Manual Apply (1 day)
- Run `patch_parser.parse` on the received reply; extract patch blocks when present.
- UI: show a non-blocking “Patches detected” call-to-action; open existing diff/apply dialog.
- Handle parse failures gracefully and surface errors to the user.
- Acceptance: patches from an assistant reply can be reviewed and successfully applied.

### S4 – Hardening & Docs (1 day)
- Error handling: login required, DOM not found, rejected input, provider rate-limit.
- Fallback: clipboard mode with guidance if native messaging/DOM injection fails.
- Telemetry/logging: local debug logs toggle; clear user-facing errors.
- Contributor docs: install steps for extension + native host; troubleshooting.
- Acceptance: end-to-end flow is reliable on a clean machine with documented setup.

## Definition of Done (M1)
- End-to-end demo: select project → generate prompt → Send → receive full reply in-app → detect/apply patch.
- Works on ChatGPT in Chrome with native messaging enabled; clipboard fallback documented.
- No crashes; clear user messages for known failure modes; basic unit tests for protocol/adapter helpers.

## Risks & Mitigations
- DOM changes: encapsulate selectors in a versioned adapter; add health checks and clipboard fallback.
- Prompt size limits: preflight size checks; chunking; warn on truncation.
- Permissions friction: minimal MV3 permissions; installation guide and validator in app.

## Test Plan
- Local E2E on ChatGPT: small prompt, large prompt, patch-producing prompt.
- Negative cases: logged out, site redesign (selectors fail), native host missing.
- Regression: ensure `patch_controller` behavior unchanged except for new entry points.
