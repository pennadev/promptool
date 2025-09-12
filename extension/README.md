# LLM Prompt Builder – Chrome Extension (MV3)

Purpose
- Connects to the native host `com.llmpb.bridge` and relays messages between the desktop app and the AI Studio page.
- Background: `background.js` establishes the native connection and forwards prompt payloads to the active tab.
- Content: `content.js` (placeholder) receives prompt payloads; implement composer fill/send next.

Development
- Load unpacked from the `extension/` directory in `chrome://extensions`.
- Ensure the Native Host is registered (see `native_host/README.md`).
- Open AI Studio in a tab, then click “Send to Web” in the app; background logs will show the flow.

Permissions
- `nativeMessaging`, `tabs`, `activeTab`, `scripting`.
- Host permissions for `https://aistudio.google.com/*`.

Next Steps (M1)
- Implement composer fill/send in `content.js` using selectors from `AISTUDIO_ADAPTER_GUIDE.md`.
- Add streaming capture via `MutationObserver` and send deltas back through the native host (`STREAM_DELTA/STREAM_COMPLETE`).
