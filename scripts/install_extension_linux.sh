#!/usr/bin/env bash
set -euo pipefail

# Installs the Chrome Native Messaging host manifest for Linux and helps you
# load the unpacked extension. You must provide the Extension ID (or run Chrome
# with --load-extension and read it from chrome://extensions).

usage() {
  cat << EOF
Usage: $0 [--browser chrome|chromium|brave] --extension-id EXT_ID

Options:
  --browser        Target browser (default: auto-detect)
  --extension-id   The extension ID (e.g., abcdefghijklmnopabcdefghi)

Tips:
  - To quickly run the extension without permanent install, use:
      scripts/launch_chrome_with_extension.sh
    Then copy the Extension ID from chrome://extensions and rerun this script
    with --extension-id.
EOF
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
HOST_PATH="$REPO_ROOT/native_host/host.py"

if [[ ! -f "$HOST_PATH" ]]; then
  echo "ERROR: host.py not found at $HOST_PATH" >&2
  exit 1
fi

chmod +x "$HOST_PATH" || true

EXT_ID=""
BROWSER=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --browser)
      BROWSER="$2"; shift 2 ;;
    --extension-id)
      EXT_ID="$2"; shift 2 ;;
    -h|--help)
      usage; exit 0 ;;
    *)
      echo "Unknown arg: $1" >&2; usage; exit 1 ;;
  esac
done

if [[ -z "$BROWSER" ]]; then
  if command -v google-chrome >/dev/null 2>&1; then
    BROWSER="chrome"
  elif command -v chromium >/dev/null 2>&1 || command -v chromium-browser >/dev/null 2>&1; then
    BROWSER="chromium"
  elif command -v brave-browser >/dev/null 2>&1; then
    BROWSER="brave"
  else
    echo "ERROR: Could not detect Chrome/Chromium/Brave. Use --browser." >&2
    exit 1
  fi
fi

case "$BROWSER" in
  chrome)   CONFIG_DIR="$HOME/.config/google-chrome" ;;
  chromium) CONFIG_DIR="$HOME/.config/chromium" ;;
  brave)    CONFIG_DIR="$HOME/.config/BraveSoftware/Brave-Browser" ;;
  *) echo "Unsupported browser: $BROWSER" >&2; exit 1 ;;
esac

HOSTS_DIR="$CONFIG_DIR/NativeMessagingHosts"
MANIFEST_PATH="$HOSTS_DIR/com.llmpb.bridge.json"

mkdir -p "$HOSTS_DIR"

if [[ -z "$EXT_ID" ]]; then
  echo "\nYou must supply --extension-id. If you haven't loaded the extension yet, run:"
  echo "  scripts/launch_chrome_with_extension.sh"
  echo "Then open chrome://extensions, enable Developer mode, and read the ID."
  exit 2
fi

cat > "$MANIFEST_PATH" << JSON
{
  "name": "com.llmpb.bridge",
  "description": "LLM Prompt Builder bridge",
  "path": "${HOST_PATH}",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://${EXT_ID}/"
  ]
}
JSON

echo "Installed native host manifest: $MANIFEST_PATH"
echo "- Host path: $HOST_PATH"
echo "- Allowed extension: chrome-extension://${EXT_ID}/"
echo "\nNext steps:"
echo "1) Load/Reload the extension (if not already) from: $REPO_ROOT/extension"
echo "2) Start the desktop app; open AI Studio tab; click 'Send to Web'"
echo "3) In the app, watch the Web Chat status for connection updates"
