# AI Studio Web Adapter – DOM and Implementation Notes

## Scope
Target: Google AI Studio web chat experience (HTML snapshots: `aistudio_htmlsoup.html` – transcript; `aistudi_htmlsoup_2.html` – composer). This guide extracts stable DOM patterns to build a robust Chrome extension site adapter for sending prompts and capturing assistant responses.

## Key Containers & Turns
- Transcript root: `ms-chat-session` with scroll area `ms-autoscroll-container.hide-scrollbar`.
- Turn nodes: `ms-chat-turn` elements, each containing `div.chat-turn-container` with role classes:
  - User turns: `div.chat-turn-container.user`.
  - Model turns: `div.chat-turn-container.model`.
- Turn identity: each `ms-chat-turn` has `id="turn-<UUID>"`. Use this for navigation and correlation.
- Turn content wrapper: `div.turn-content` inside the container.

## Message Content Structure
- Text content: under `div.turn-content > ms-prompt-chunk > ms-text-chunk > ms-cmark-node`.
  - Flatten using `.innerText` on the `ms-cmark-node` subtree to preserve readable Markdown text.
  - Code blocks may appear via cmark rendering; treat as literal text if block tags are absent.
- “Thoughts” panel (exclude by default): `ms-thought-chunk` inside an Angular Material accordion labeled “Thoughts (experimental)”.
  - Header contains an image with `class="thinking-progress-icon"` and a `mat-expansion-panel`. Do not include this content in the assistant reply payload.

## Controls & Navigation
- Rerun: `button[name="rerun-button"]` within `.actions.hover-or-edit` (optional integration).
- More options: `ms-chat-turn-options` (not required for M1 but useful for future actions).
- Scrollbar navigation: `ms-prompt-scrollbar[role="toolbar"]` creates buttons per turn.
  - Button id maps to turn id: `#scrollbar-item-<UUID>` has `aria-controls="turn-<UUID>"`.

## Streaming & Completion Signals
- Streaming capture: attach a `MutationObserver` to `ms-chat-session` (or narrower: the latest `.chat-turn-container.model .turn-content`). Collect deltas as `ms-text-chunk`/`ms-cmark-node` nodes appear or update.
- Completion heuristic (preferred): presence of the run-time pill in the footer: `.turn-footer .xap-inline-dialog.model-run-time-pill` (e.g., “16.1s”) signals the model turn is complete.
- Secondary heuristics: scrollbar item becomes active for the last turn; absence of new text-chunk mutations for N ms.

## Composer & Send

Snapshot reference: `aistudi_htmlsoup_2.html` includes the input composer and Run button.

Stable selectors
- Composer root: `ms-prompt-input-wrapper`
- Container: `.prompt-input-wrapper-container`
- Text input wrapper: `.text-input-wrapper`
- Textarea: `ms-autosize-textarea > textarea.textarea[placeholder="Start typing a prompt"][aria-label="Start typing a prompt"]`
- Run button: `ms-run-button > button.run-button[aria-label="Run"][type="submit"]`
- Add/attachments (optional): `ms-add-chunk-menu > button[aria-label^="Insert assets"]`

Notes
- Avoid Angular internals (`_ngcontent-*`, `ng-star-inserted`, `ng-tns-*`) in selectors.
- Run toggles `disabled`/`aria-disabled`; rely on attributes/properties for state.

Injection algorithm
1) Ensure ready: wait for `ms-prompt-input-wrapper` and the textarea to exist; `scrollIntoView` if needed.
2) Focus and set value: call the textarea’s value setter, then dispatch `input` (and optionally `change`) with `{ bubbles: true }`.
3) Wait for send-ready: poll the Run button until `disabled` attribute is absent and `aria-disabled="false"`.
4) Trigger send: click the Run button; fallback to synthesizing `Ctrl+Enter` if necessary.
5) Verify dispatch: confirm a new user turn is appended before listening for the model response.

Observability hooks
- Pre-send: textarea `.value.length` equals prompt length.
- Post-send: textarea clears; Run returns to disabled; new user turn appears.
- Errors: if DOM not found or send fails, notify the app to switch to clipboard mode.

Edge cases & fallbacks
- Autosize: `ms-autosize-textarea` height updates via `input`; no special handling needed.
- Focus traps: close open menus (e.g., `ms-add-chunk-menu`) before injection (send `Escape`).
- Disabled forever: re-fire `input`; ensure prompt non-empty; check composer not inert/disabled.
- Clipboard fallback: paste via permissions or prompt user for manual paste if injection is blocked.

Adapter contract (M1)
- `ensureReady()`: composer and run button available.
- `fillAndSend(prompt: string)`: inject prompt and dispatch via Run.
- `isSending()`: transient state while submit in progress.
- `hasCleared()`: textarea empty after successful dispatch.

Selector summary
- Textarea: `document.querySelector('ms-prompt-input-wrapper ms-autosize-textarea > textarea.textarea')`
- Run: `document.querySelector('ms-prompt-input-wrapper ms-run-button > button.run-button[aria-label="Run"]')`
- Attach: `document.querySelector('ms-prompt-input-wrapper ms-add-chunk-menu > button[aria-label^="Insert assets"]')`

## Extraction Rules (Adapter)
- Select newest model turn: `document.querySelectorAll('ms-chat-turn .chat-turn-container.model')` and pick the last.
- Read text: within that turn, accumulate `.innerText` from `ms-prompt-chunk ms-text-chunk ms-cmark-node` in DOM order.
- Exclusions: ignore any `ms-thought-chunk` subtree and non-content UI labels like `.author-label`, `.turn-information`, and footer badges.
- Normalization: collapse excessive whitespace, preserve paragraph breaks, and keep fenced code text literal.

## Resilience & Anti-Fragility
- Avoid Angular-internal attributes (e.g., `_ngcontent-*`, `ng-star-inserted`).
- Prefer element tags (`ms-*`) and semantic class names present in the snapshot: `chat-turn-container`, `turn-content`, `model`, `user`, `turn-footer`, `model-run-time-pill`.
- DOM drift handling: if no composer found, degrade to clipboard workflow with user prompt. If transcript structure changes, fall back to `.innerText` on the entire `.turn-content` and re-apply finer parsing.

## Adapter Checklist (M1)
- Ready check: transcript root and at least one `ms-chat-turn` are present.
- Send path: composer located and text injected; send action succeeds (UI shows a new user turn).
- Receive path: latest model turn observed; on completion, full text returned to the app.
- Patch path: pass the captured text to `patch_parser.parse`; if patches exist, surface to the app’s patch dialog.

## Known Selectors (from snapshot)
- Transcript: `ms-chat-session`, `ms-autoscroll-container.hide-scrollbar`.
- Turn containers: `ms-chat-turn`, `.chat-turn-container.user`, `.chat-turn-container.model`.
- Content: `.turn-content > ms-prompt-chunk > ms-text-chunk > ms-cmark-node`.
- Exclude: `ms-thought-chunk`.
- Footer completion badge: `.turn-footer .xap-inline-dialog.model-run-time-pill`.
- Rerun: `button[name="rerun-button"]`.
- Navigation: `ms-prompt-scrollbar button[id^="scrollbar-item-"]` with `aria-controls` mapping to `#turn-…`.
