#!/usr/bin/env bash
set -euo pipefail

# Launches Chrome/Chromium with the unpacked extension loaded for this session.
# This makes it easy to get the Extension ID and test quickly.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
EXT_PATH="$REPO_ROOT/extension"
PROFILE_DIR="$REPO_ROOT/.chrome-dev-profile"

mkdir -p "$PROFILE_DIR"

CHROME_BIN="${CHROME_BIN:-}"
if [[ -z "$CHROME_BIN" ]]; then
  if command -v google-chrome >/dev/null 2>&1; then
    CHROME_BIN="google-chrome"
  elif command -v chromium >/dev/null 2>&1; then
    CHROME_BIN="chromium"
  elif command -v chromium-browser >/dev/null 2>&1; then
    CHROME_BIN="chromium-browser"
  elif command -v brave-browser >/dev/null 2>&1; then
    CHROME_BIN="brave-browser"
  else
    echo "ERROR: Could not find Chrome/Chromium/Brave in PATH. Set CHROME_BIN." >&2
    exit 1
  fi
fi

echo "Launching $CHROME_BIN with extension from: $EXT_PATH"
"$CHROME_BIN" --user-data-dir="$PROFILE_DIR" --disable-extensions-except="$EXT_PATH" --load-extension="$EXT_PATH" chrome://extensions/ >/dev/null 2>&1 &
disown || true
echo "Tip: In chrome://extensions, enable Developer mode to see the Extension ID."

