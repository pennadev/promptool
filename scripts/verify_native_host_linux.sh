#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat << EOF
Usage: $0 --browser chrome|chromium|brave --extension-id EXT_ID

Checks native host manifest location, contents, and host script path.
EOF
}

EXT_ID=""
BROWSER=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --browser) BROWSER="$2"; shift 2 ;;
    --extension-id) EXT_ID="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1"; usage; exit 1 ;;
  esac
done

if [[ -z "$BROWSER" || -z "$EXT_ID" ]]; then
  usage; exit 2
fi

case "$BROWSER" in
  chrome)   CONFIG_DIR="$HOME/.config/google-chrome" ;;
  chromium) CONFIG_DIR="$HOME/.config/chromium" ;;
  brave)    CONFIG_DIR="$HOME/.config/BraveSoftware/Brave-Browser" ;;
  *) echo "Unsupported browser: $BROWSER"; exit 1 ;;
esac

HOSTS_DIR="$CONFIG_DIR/NativeMessagingHosts"
MANIFEST_PATH="$HOSTS_DIR/com.llmpb.bridge.json"

echo "Manifest path: $MANIFEST_PATH"
if [[ ! -f "$MANIFEST_PATH" ]]; then
  echo "ERROR: Manifest not found."; exit 3
fi

echo "Manifest contents:"; cat "$MANIFEST_PATH" | sed 's/\s\s*/ /g'

NAME=$(jq -r .name "$MANIFEST_PATH" 2>/dev/null || python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["name"])' "$MANIFEST_PATH")
if [[ "$NAME" != "com.llmpb.bridge" ]]; then
  echo "ERROR: name should be com.llmpb.bridge (got: $NAME)"; exit 4
fi

ALLOWED=$(grep -o "chrome-extension://[a-z]*/" "$MANIFEST_PATH" || true)
echo "Allowed origins: $ALLOWED"
if ! grep -q "chrome-extension://$EXT_ID/" "$MANIFEST_PATH"; then
  echo "ERROR: allowed_origins does not include chrome-extension://$EXT_ID/"; exit 5
fi

HOST_PATH=$(jq -r .path "$MANIFEST_PATH" 2>/dev/null || python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["path"])' "$MANIFEST_PATH")
echo "Host path: $HOST_PATH"
if [[ ! -x "$HOST_PATH" ]]; then
  echo "ERROR: host path not executable or missing"; exit 6
fi

echo "Python: $(python3 -V 2>&1)"
echo "OK: Manifest and host look correct. Reload the extension and watch background logs."

