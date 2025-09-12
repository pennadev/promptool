# Native Messaging Host (Bridge)

This Python script relays messages between the Chrome extension and the desktop app using a local TCP socket.

- Entry: `host.py` (Python 3.11+).
- App bridge: connects to `127.0.0.1:32289` (configurable via `LLMPB_BRIDGE_HOST`/`LLMPB_BRIDGE_PORT`).
- Protocol: JSON over stdio with 4-byte length framing (Chrome) ⇄ JSON lines over TCP (app).

Installation (manual, dev)
- Create a native host manifest that points to `host.py` and install it in Chrome’s native messaging hosts directory.
- Add the extension’s ID to the manifest `allowed_origins`.

Manifest template (edit paths/ids accordingly):
```
{
  "name": "com.llmpb.bridge",
  "description": "LLM Prompt Builder bridge",
  "path": "/absolute/path/to/host.py",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://<EXTENSION_ID>/"
  ]
}
```

Troubleshooting
- Ensure the app is running and listening on 127.0.0.1:32289 (Chat panel shows status).
- Check Python in PATH and permissions to execute `host.py`.
- Use Chrome’s `chrome://extensions` → Inspect views to see background errors.
