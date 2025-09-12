#!/usr/bin/env bash
set -euo pipefail

# Installs the Chrome Native Messaging host manifest specifically for Brave on Linux.
# After running, reload the extension in Brave (brave://extensions) and test.

usage() {
  cat << EOF
Usage: $0 --extension-id EXT_ID

Arguments:
  --extension-id   The Brave extension ID (from brave://extensions)

Tips:
  1) Run scripts/launch_brave_with_extension.sh to load the unpacked extension
     and copy the ID from brave://extensions (Developer mode).
  2) Then rerun this script with --extension-id.
EOF
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
HOST_PATH="$REPO_ROOT/native_host/host.py"
CONFIG_DIR="$HOME/.config/BraveSoftware/Brave-Browser"
HOSTS_DIR="$CONFIG_DIR/NativeMessagingHosts"
MANIFEST_PATH="$HOSTS_DIR/com.llmpb.bridge.json"

EXT_ID=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --extension-id) EXT_ID="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; usage; exit 1 ;;
  esac
done

if [[ -z "$EXT_ID" ]]; then
  echo "ERROR: --extension-id is required." >&2
  usage
  exit 2
fi

if [[ ! -f "$HOST_PATH" ]]; then
  echo "ERROR: host.py not found at $HOST_PATH" >&2
  exit 3
fi

chmod +x "$HOST_PATH" || true
mkdir -p "$HOSTS_DIR"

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

echo "Installed native host manifest for Brave: $MANIFEST_PATH"
echo "- Host path: $HOST_PATH"
echo "- Allowed extension: chrome-extension://${EXT_ID}/"
echo
echo "Next steps:"
echo "  1) Reload the extension in brave://extensions"
echo "  2) Open AI Studio and check background logs (Inspect service worker)"
echo "  3) Start the desktop app and click 'Send to Web'"

