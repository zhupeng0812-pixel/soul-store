#!/usr/bin/env bash
set -euo pipefail

if command -v chromium >/dev/null 2>&1; then
  chromium --version >/dev/null
elif command -v chromium-browser >/dev/null 2>&1; then
  chromium-browser --version >/dev/null
else
  echo "chromium binary not found" >&2
  exit 1
fi

python3 --version >/dev/null
rg --version >/dev/null
summarize --help >/dev/null
test -d /app/skills/summarize
test -f /app/skills/summarize/_meta.json
grep -q 'steipete/tap/summarize' /app/skills/summarize/SKILL.md
test ! -d /app/skills/apple-notes
test ! -d /app/skills/spotify-player
test -f /app/plugins/metaso/openclaw.plugin.json
openclaw plugins list --json | grep -q '"metaso"'
test "$(id -un)" = "node"
