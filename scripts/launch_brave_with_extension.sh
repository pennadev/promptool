#!/usr/bin/env bash
set -euo pipefail

# Launches Brave with the unpacked extension for this session.
# Helps you quickly get the Extension ID from brave://extensions.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
EXT_PATH="$REPO_ROOT/extension"
PROFILE_DIR="$REPO_ROOT/.brave-dev-profile"

mkdir -p "$PROFILE_DIR"

BRAVE_BIN="${BRAVE_BIN:-}"
if [[ -z "$BRAVE_BIN" ]]; then
  if command -v brave-browser >/dev/null 2>&1; then
    BRAVE_BIN="brave-browser"
  elif command -v brave >/dev/null 2>&1; then
    BRAVE_BIN="brave"
  else
    echo "ERROR: Could not find brave-browser in PATH. Set BRAVE_BIN and retry." >&2
    exit 1
  fi
fi

echo "Launching $BRAVE_BIN with extension from: $EXT_PATH"
"$BRAVE_BIN" --user-data-dir="$PROFILE_DIR" \
  --disable-extensions-except="$EXT_PATH" \
  --load-extension="$EXT_PATH" \
  brave://extensions/ >/dev/null 2>&1 &
disown || true
echo "Tip: In brave://extensions, enable Developer mode to see the Extension ID."

