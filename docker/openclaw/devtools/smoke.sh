#!/usr/bin/env bash
set -euo pipefail

git --version >/dev/null
curl --version >/dev/null
jq --version >/dev/null
rg --version >/dev/null
python3 --version >/dev/null
zip -v >/dev/null
unzip -v >/dev/null
test -d /app/skills/summarize
test -f /app/skills/summarize/_meta.json
grep -q 'steipete/tap/summarize' /app/skills/summarize/SKILL.md
test ! -d /app/skills/apple-notes
test ! -d /app/skills/spotify-player
test -f /app/plugins/metaso/openclaw.plugin.json
openclaw plugins list --json | grep -q '"metaso"'
test "$(id -un)" = "node"
